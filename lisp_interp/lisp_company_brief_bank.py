"""What company-brief and company-red-flags say of a bank: its Call Reports' figures, what its stock is priced at beside its tangible
book value, and the warning signs, each with why it matters.

A bank's statements, as Financial Modeling Prep has them, leave out what a bank is judged by (its tangible book value, its bad loans,
what it pays for its deposits), and for a bank that doesn't file with the SEC there are none at all. The banks themselves report every
quarter to the FDIC, and their holding company to the Federal Reserve, whether or not they file with the SEC. small-bank-screen has worked
all of it out (lisp_bank_screen.BankGroup); here it is put in words, for one company of any size.

find_bank gives the banks behind a stock, price_parts, bank_lines, and bank_red_flags the text."""

import lisp_bank_screen
import lisp_fdic_facts
from lisp_core import LispError

MILLION, BILLION, TRILLION = 1e6, 1e9, 1e12
PERCENT = 100.0
BANK_WORD = "Bank"                      # FMP's industries of banks have it ("Banks - Regional", "Banks - Diversified")
FINANCIAL_SECTOR = "Financial Services"
LEAST_BOND_LOSS_TOLD = 0.001            # losses on bonds of a smaller part of the book value than this aren't mentioned


class Bank:
    """The banks behind a stock: their figures (a lisp_bank_screen.BankGroup), and what the company is worth in the market, in dollars, by
    FMP and by Schwab's price and shares (None for one not known)."""

    def __init__(self, group, market_value, schwab_market_value=None):
        self.group, self.market_value, self.schwab_market_value = group, market_value, schwab_market_value


def is_bank(profile):
    """Whether FMP's profile of a company says it is a bank, or may be one: a financial company with no SEC number. (A broker or a
    card company that owns a bank isn't one: its banks are only a part of it.)"""
    return profile.get("sector") == FINANCIAL_SECTOR and (BANK_WORD in str(profile.get("industry") or "") or not profile.get("cik"))


def find_group(credentials_path, ticker, profile, who):
    """The BankGroup of a company: the one small-bank-screen gives the ticker, or the one with the name and state FMP has for it (a bank
    with no holding company, such as Hingham Institution for Savings, files with the FDIC, and the SEC doesn't list it), or the one with
    the name Schwab gives it. An error if there is none."""
    groups = lisp_fdic_facts.bank_groups_with_tickers(credentials_path, who)
    name, state = lisp_bank_screen.matching_name(profile.get("companyName") or ""), str(profile.get("state") or "").upper()
    named = [g for g in groups if g.ticker is None and not g.foreign and g.state == state and lisp_bank_screen.matching_name(g.name) == name]
    with_ticker = [g for g in groups if g.ticker is not None and g.ticker.upper() == ticker.upper()]
    if with_ticker or len(named) == 1:
        return (with_ticker or named)[0]
    banks, _ = lisp_fdic_facts.banks_of(credentials_path, ticker, who)
    for group in groups:
        if banks[0][0] in group.certs:
            return group
    raise LispError("%s: the FDIC has no Call Report of it for the latest quarter" % who)


def find_bank(credentials_path, ticker, profile, who):
    """The Bank of a company with this ticker and FMP profile, and a note if it should have one and it wasn't found: (Bank or None, note
    or None)."""
    if not is_bank(profile):
        return None, None
    try:
        group = find_group(credentials_path, ticker, profile, who)
    except LispError as problem:
        return None, str(problem).removeprefix(who + ": ")
    if group.ticker is None:
        group.ticker = ticker                       # (one that small-bank-screen hasn't found)
    lisp_bank_screen.give_local_figures(credentials_path, [group], None, who)
    try:
        quote = lisp_bank_screen.schwab_quotes(credentials_path, [ticker], who).get(ticker)
    except LispError:
        quote = None                                # (not signed in to Schwab)
    schwab_market_value = quote.price * quote.shares if quote is not None and quote.shares else None
    return Bank(group, lisp_bank_screen.positive(profile.get("marketCap")), schwab_market_value), None


# ---------------------------------------------------------------------------
# The text
# ---------------------------------------------------------------------------

def money(dollars):
    """Dollars as people say them: $1.2 billion, $15 million, $4.5 million."""
    sign, size = "-" if dollars < 0 else "", abs(dollars)
    if size >= TRILLION:
        return "%s$%.1f trillion" % (sign, size / TRILLION)
    if size >= BILLION:
        return "%s$%.1f billion" % (sign, size / BILLION)
    return "%s$%.*f million" % (sign, 0 if size >= 10 * MILLION else 1, size / MILLION)


def share(fraction, places=1):
    """A fraction as a percent, "?" if it isn't known."""
    return "?" if fraction is None else "%.*f%%" % (places, PERCENT * fraction)


def price_parts(bank, earnings_known):
    """What the stock is priced at, as parts of a sentence: times its tangible book value, and times its earnings unless they are known
    already (from its statements)."""
    parts = []
    if not bank.market_value:
        return parts
    book, book_from = bank.group.tangible_book()
    if book > 0:
        times_book = "%.2f" % (bank.market_value / book)
        parts.append("%s times its tangible book value (%s: %s)" % (times_book, book_from, money(book)))
        after_losses = book - bank.group.bond_losses
        times_after = "%.2f" % (bank.market_value / after_losses) if bank.group.bond_losses > 0 and after_losses > 0 else times_book
        if times_after != times_book:
            parts.append("%s times what is left of it after the losses on bonds held to maturity" % times_after)
    earnings, earnings_from = bank.group.earnings()
    if not earnings_known and earnings > 0:
        parts.append("%.1f times the earnings of four quarters (%s: %s)" % (bank.market_value / earnings, earnings_from, money(earnings)))
    return parts


def price_doubt(bank):
    """What to be told if the market value looks wrong, which for a stock that hardly trades it may be: "" if nothing does."""
    doubts, another_class = [], ""
    ours, schwabs = bank.market_value, bank.schwab_market_value
    if ours and schwabs and not lisp_bank_screen.within(lisp_bank_screen.MARKET_CAPS_AGREE, ours, schwabs):
        if schwabs > ours:
            another_class = " (it may have another class of shares, which FMP doesn't count and Schwab does)"
        doubts.append("FMP has its market value as %s, but Schwab's price and shares make it %s%s: one has the wrong number of shares, so "
                      "find the number in its own reports before believing what it is priced at" % (money(ours), money(schwabs), another_class))
    earnings, _ = bank.group.earnings()
    if not another_class and ours and 0 < ours < lisp_bank_screen.LEAST_PRICE_TO_EARNINGS * earnings:
        doubts.append("at under %d times its earnings, it may have another class of shares that isn't counted"
                      % lisp_bank_screen.LEAST_PRICE_TO_EARNINGS)
    return "; ".join(doubts)


def bank_lines(bank):
    """The section on the banks: its title, and its sentences, a paragraph to each."""
    g, m = bank.group, bank.group.measures()
    count = len(g.certs)
    title = "Its bank%s (Call Reports to the FDIC, as of %s)" % ("" if count == 1 else "s", g.report_date.isoformat())
    paragraphs = ["%s, %s: %s (FDIC certificate%s %s), with %s of assets, %s of loans, and %s of deposits."
                  % (g.name, g.state, "1 bank" if count == 1 else "%d banks" % count, "" if count == 1 else "s",
                     ", ".join(str(cert) for cert in g.certs), money(g.assets), money(g.amount("LNLSGR")), money(g.amount("DEP")))]
    earnings, earnings_from = g.earnings()
    on_equity = m["return-on-tangible-equity"]
    paragraphs.append("Earnings: %s over four quarters (%s)%s. The banking alone: a return of %s on assets, costs of %s of revenue, and "
                      "%s paid on deposits."
                      % (money(earnings), earnings_from, "" if on_equity is None else ", %s of its tangible equity" % share(on_equity),
                         share(m["return-on-assets"], 2), share(m["efficiency"], 0), share(m["deposit-cost"], 2)))
    growth, growth_from = g.tangible_book_growth()
    text = "Capital: tangible equity is %s of tangible assets." % share(m["tangible-equity-ratio"])
    if growth is not None:
        text += " Tangible book value %s %s in a year (%s)." % ("grew" if growth >= 0 else "fell", share(abs(growth)), growth_from)
    if (g.bond_loss_share() or 0.0) > LEAST_BOND_LOSS_TOLD:
        text += " Losses on bonds held to maturity, after tax, are %s of it, and not in its books." % share(g.bond_loss_share())
    paragraphs.append(text)
    paragraphs.append("Loans: %s are nonperforming (foreclosed property counted), and %s were charged off in four quarters. The allowance "
                      "for losses is %s of the noncurrent loans. Commercial real estate is %s of capital, and construction %s."
                      % (share(m["nonperforming"], 2), share(m["net-charge-offs"], 2),
                         "more than ten times" if (m["reserves-to-noncurrent"] or 0) > 10 else share(m["reserves-to-noncurrent"], 0),
                         share(m["cre-to-capital"], 0), share(m["construction-to-capital"], 0)))
    paragraphs.append("Deposits: loans are %s of them; %s are uninsured (an estimate), and %s are brokered."
                      % (share(m["loans-to-deposits"], 0), share(m["uninsured"], 0), share(m["brokered"])))
    change = g.house_price_change(1)
    local = [] if change is None else ["house prices %s %.1f%% in a year" % ("rose" if change >= 0 else "fell", abs(change))]
    if g.delinquency is not None and g.delinquency.late_90 is not None:
        local.append("%.1f%% of all mortgages are 90 or more days late" % g.delinquency.late_90)
    if local:
        paragraphs.append("Where it lends: %s." % ", and ".join(local))
    return title, paragraphs


def bank_red_flags(bank, loss_told=False):
    """The warning signs the banks show (lisp_bank_screen.BankGroup.warnings), each a sentence or two: what was found, and why it may
    matter. loss_told says that a loss over the last four quarters is among the company's flags already."""
    g, m = bank.group, bank.group.measures()
    earnings, earnings_from = g.earnings()
    book, book_from = g.tangible_book()
    texts = {
        "CRE": "Its commercial real estate loans are %s of its capital. Above %s regulators look harder at a bank, since such loans "
               "go bad together when property prices fall." % (share(m["cre-to-capital"], 0), share(lisp_bank_screen.CRE_GUIDE, 0)),
        "construction": "Its construction and land loans are %s of its capital, over the regulators' guide of %s: these are the first "
                        "to go bad in a downturn." % (share(m["construction-to-capital"], 0), share(lisp_bank_screen.CONSTRUCTION_GUIDE, 0)),
        "reserves": "Its allowance for loan losses (%s) is less than its loans that are already noncurrent (%s): it may have to take more "
                    "losses from its earnings." % (money(g.amount("LNATRES")), money(g.amount("NCLNLS"))),
        "nonperforming": "%s of its loans and foreclosed property is nonperforming; over %s is a sign of trouble."
                         % (share(m["nonperforming"]), share(lisp_bank_screen.NONPERFORMING_GUIDE, 0)),
        "uninsured": "About %s of its deposits are above what the FDIC insures: they are the first to leave when a bank is doubted, as at "
                     "Silicon Valley Bank." % share(m["uninsured"], 0),
        "brokered": "%s of its deposits came through brokers: they go to whichever bank pays most, and a bank whose capital falls may not "
                    "take more." % share(m["brokered"], 0),
        "loans/deposits": "It has lent more than its deposits (%s of them), so it depends on borrowing." % share(m["loans-to-deposits"], 0),
        "thin capital": "Its tangible equity is only %s of its tangible assets (under %s, the banking alone): a small loss on what it owns "
                        "takes a large part of it." % (share(m["tangible-equity-ratio"]), share(lisp_bank_screen.TANGIBLE_EQUITY_GUIDE, 0)),
        "bond losses": "The bonds it means to hold to maturity would sell for less than they cost. The loss, after tax, is %s of its "
                       "tangible book value, which doesn't show it." % share(g.bond_loss_share()),
        "losing money": "It lost %s over four quarters (%s)." % (money(-earnings), earnings_from),
        "house prices": "House prices where it lends fell %.1f%% in the last year: what stands behind its mortgages is worth less."
                        % abs(g.house_price_change(1) or 0.0),
    }
    flags = [texts[sign] for sign in g.warnings() if not (sign == "losing money" and loss_told)]
    if book <= 0:
        flags.append("Nothing is left of its common stockholders' tangible book value (%s, %s): its debts and its preferred stock come to "
                     "more than what it owns, goodwill aside." % (money(book), book_from))
    return flags
