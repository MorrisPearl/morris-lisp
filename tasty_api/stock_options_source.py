"""
stock_options_source.py
=========================
tastytrade data source for a single stock's (or ETF's) listed equity
options: the full chain via `get_option_chain`, filtered to the N
strikes nearest the underlying's price per expiration, real bid/ask/
last/volume/open-interest via the one-shot `get_market_data_by_type`
REST call, and implied volatility + delta via the same streamed-Greeks
approach `tastytrade_source.py` uses for futures options (IV isn't in
the REST market-data snapshot for equity options either -- only the
DXLink Greeks stream publishes it).

What every fetch does -- signing in, asking for prices, streaming the Greeks, choosing the nearest strikes, and saying
what went wrong -- is FetchWorker's, in tastytrade_source.py.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd

from tastytrade_source import SDK_CHANGED_NOTE, FetchWorker, _maybe_await, _option_type_label, _pick_price, nearest_strikes

try:
    from tastytrade.instruments import get_option_chain
    from tastytrade.market_data import get_market_data_by_type
except ImportError:
    pass


COLUMNS = [
    "Symbol", "Type", "Strike", "Expiration Date", "Days to Expiration",
    "Underlying Price", "Bid", "Ask", "Mid", "Last Price",
    "Implied Volatility", "Delta", "Volume", "Open Interest",
]


class TastytradeStockOptionsFetchWorker(FetchWorker):
    failure_note = SDK_CHANGED_NOTE + " Or the ticker may not have listed options."

    def __init__(self, credentials_path: str, ticker: str, max_expirations: int = 6,
                 max_strikes_per_expiration: int = 20, greeks_timeout: float = 25.0, parent=None):
        super().__init__(credentials_path, parent)
        self.ticker = ticker.strip().upper()
        self.max_expirations = max_expirations
        self.max_strikes_per_expiration = max_strikes_per_expiration
        self.greeks_timeout = greeks_timeout

    def run(self):
        if not self.ticker:
            self.failed.emit("Enter a ticker symbol first.")
            return
        super().run()

    async def _fetch_async(self) -> pd.DataFrame:
        session = self._connect()

        self.progress.emit(f"Fetching option chain for {self.ticker}...")
        chain = await _maybe_await(get_option_chain(session, self.ticker))
        if not chain:
            self.progress.emit(f"No listed options found for {self.ticker}.")
            return pd.DataFrame(columns=COLUMNS)

        if self._cancel:
            return pd.DataFrame(columns=COLUMNS)

        today = dt.date.today()
        kept_expirations = sorted(e for e in chain if e >= today)[: self.max_expirations]
        if not any(chain[e] for e in kept_expirations):
            self.progress.emit("No upcoming expirations found.")
            return pd.DataFrame(columns=COLUMNS)

        self.progress.emit(f"Fetching {self.ticker} underlying price...")
        underlying_md = await _maybe_await(get_market_data_by_type(session, equities=[self.ticker]))
        underlying_price = _pick_price(underlying_md[0]) if underlying_md else None

        # --- the nearest strikes of each expiration ---
        filtered_options = []
        for expiration in kept_expirations:
            filtered_options.extend(nearest_strikes(chain[expiration], underlying_price, self.max_strikes_per_expiration))

        if self._cancel:
            return pd.DataFrame(columns=COLUMNS)

        # --- bid/ask/last/volume/open interest ---
        option_symbols = [o.symbol for o in filtered_options if o.symbol]
        self.progress.emit(f"Fetching quotes for {len(option_symbols)} option contract(s)...")
        md_by_symbol = await self._market_data(session, "options", option_symbols)

        if self._cancel:
            return pd.DataFrame(columns=COLUMNS)

        greeks_by_symbol = await self._greeks(session, filtered_options)

        rows = []
        for opt in filtered_options:
            md = md_by_symbol.get(opt.symbol)
            greeks = greeks_by_symbol.get(opt.streamer_symbol)
            bid = float(md.bid) if md is not None and md.bid is not None else None
            ask = float(md.ask) if md is not None and md.ask is not None else None
            mid = (bid + ask) / 2 if bid is not None and ask is not None else None
            iv = greeks.volatility if greeks is not None else None
            delta = greeks.delta if greeks is not None else None

            rows.append({
                "Symbol": opt.symbol,
                "Type": _option_type_label(opt.option_type),
                "Strike": float(opt.strike_price),
                "Expiration Date": opt.expiration_date.isoformat(),
                "Days to Expiration": (opt.expiration_date - today).days,
                "Underlying Price": underlying_price,
                "Bid": bid,
                "Ask": ask,
                "Mid": mid,
                "Last Price": _pick_price(md) if md is not None else None,
                "Implied Volatility": float(iv) if iv is not None else None,
                "Delta": float(delta) if delta is not None else None,
                "Volume": getattr(md, "volume", None) if md is not None else None,
                "Open Interest": getattr(md, "open_interest", None) if md is not None else None,
            })

        return self._done(rows, COLUMNS)
