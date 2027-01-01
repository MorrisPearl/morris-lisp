#!/usr/bin/env python3
"""morris_lisp: a small, Common-Lisp-flavored Lisp interpreter with numeric
vectors, dates, regression, charts, SQLite, and access to FRED and
tastytrade market data.

HOW TO RUN IT
    In a Jupyter notebook: run  python3 install_lisp_kernel.py  once, then choose
    the "morris_lisp" kernel (see lisp_kernel.py). That is how it is usually used.
    python3 lisp_interpreter.py              the console REPL (also: python3 lisp_interpreter.py -)
    python3 lisp_interpreter.py file.lsp     run a file
    python3 lisp_interpreter.py file.lsp KO  run a file, giving it words: (command-line-arguments) is ("KO")
    From another Python program: import lisp_runner, and call lisp_runner.run_file("file.lsp") (see lisp_runner.py).
Put -v, -vv, -vvv, or --verbose=N before the file name to trace procedure
calls as they happen (see (verbose n) in lisp_interpreter_reference.md).
Every fresh environment first loads macros_init.lsp and loop.lsp (the
standard macros, such as let, while, case, and loop), then init.lsp, if it
exists (see make_global_env and load_init_file in lisp_builtins.py).
(load "file.lsp") looks in the current directory, then the directories in
LISP_PATH, then lib/ and examples/.

HOW THE CODE IS ORGANIZED
    lisp_interpreter.py   this file: the command line
    lisp_runner.py        running Lisp from Python: a new environment, a file, some text, or the console --
                          what the command line uses, and what another Python program can import
    lisp_core.py          data types, reader, evaluator, printer -- the language itself
                          (and the machinery of the debugger)
    lisp_builtins.py      the general built-in procedures, and make_global_env(),
                          which puts every builtin into a new environment
    lisp_debug.py         break, unbreak, set-debug-hook!, abort, locals, ...
    lisp_vector_math.py   arithmetic, comparisons, statistics, lags on whole vectors
    lisp_matrix.py        matrix-multiply, matrix-transpose, matrix-inverse, matrix-solve, identity-matrix
    lisp_regex.py         regex-search, regex-replace, ...: regular expressions
    lisp_tables.py        tables: filter, sort, group, join, describe
    lisp_stratify.py      stratify, stratify-all, stratify-plan: stratification tables
    lisp_explore.py       table-profile, table-missing, table-outliers, table-correlations: a first look at a table
    lisp_time_series.py   month numbers and monthly time series
    lisp_regression.py    linear-, lad-, quantile-, logistic-, poisson-, ridge-, lasso-, nonlinear-regression, spline- forms, model-report, ...
    lisp_simplex.py       lp-read-file, lp-solve: linear programming (uses simplex/)
    lisp_finance.py       day counts, npv, irr, yield, duration, convexity, payment
    lisp_options.py       bsm-price, implied-vol, the Greeks, black-price, american-price (option prices)
    lisp_clock.py         current-time, time-add, sleep, sleep-until
    lisp_charts.py        the plot- builtins, and save-chart
    lisp_plot_chart.py    plot-chart, plot-histogram, plot-panels
    lisp_maps.py          census-shapes, plot-map, plot-county-map  (maps, from the Census's boundary files)
    lisp_shapefiles.py    read-shapefile  (any shapefile as a table, its projection undone)
    lisp_map_layers.py    map-layer, clickable-map, plot-map-layers  (maps of several layers, whose places can be clicked)
    lisp_map_classes.py   colors for categories and classes on a map
    lisp_map_zoom.py      zooming and panning a clickable-map
    lisp_world_maps.py    world-shapes, world-lines  (countries, provinces, districts, roads, and rivers)
    lisp_map_measures.py  map-measures  (the Census and World Bank statistics a map can color or size by)
    lisp_csv.py           load-csv, write-columns-csv
    lisp_sqlite.py        sqlite-open, sqlite-query, sqlite-write-table, ...
    lisp_cloud_database.py  cloud-database (the database of market history on Cloudflare, read through sqlite-open)
    lisp_fed_holding.py   fed-database (bank holding companies' reports to the Federal Reserve, on Cloudflare)
    lisp_http.py          http-get-json, http-get-csv, ... (downloads from any web API)
    lisp_fred.py          fred-table                       (downloads from FRED)
    lisp_nyfed.py         nyfed-rates, nyfed-rate-details  (the New York Fed's SOFR, EFFR, ...)
    lisp_data_common.py   what the data modules share: the credentials file, years, tables
    lisp_sec.py           sec-income-statement, sec-financials, ... (financial statements from the SEC)
    lisp_sec_filings.py   sec-filings, sec-filing-text, text-tone (what companies write in their filings, and its tone)
    lisp_sec_insiders.py  sec-insider-trades (what officers, directors, and large owners bought and sold: Form 4)
    lisp_special_situations.py  special-situations (tender offers, buyouts, spin-offs, bank conversions, liquidations, activists)
    lisp_insider_purchases.py  insiders-database (what every company's insiders have bought: kept on Cloudflare, by a job there that runs this file)
    lisp_insider_screen.py  insider-screen, insider-screen-backtest (companies whose insiders are buying, and whether that foretold anything)
    lisp_fdic.py          fdic-balance-sheet, fdic-financials, fdic-loan-losses, fdic-county-deposits, fdic-get, ... (bank data from the FDIC)
    lisp_hmda.py          where banks' mortgages are (the HMDA data), for lisp_house_prices.py
    lisp_house_prices.py  house-price-appreciation, expected-house-price-appreciation, bank-house-prices (Zillow, on Cloudflare)
    lisp_local_economy.py  local-jobs, local-unemployment, bank-local-economy (the BLS's QCEW and LAUS, on Cloudflare)
    lisp_sec_locations.py  company-locations, geographic-segments: where a company is, from its 10-K
    lisp_store_backtest.py  stores-database (kept on Cloudflare), store-locations-update, store-backtest
    lisp_mortgage_delinquency.py  mortgage-delinquency, bank-mortgage-delinquency (the CFPB's mortgages 30-89 and 90+ days late)
    lisp_bank_takeover.py  bank-takeover-model, -backtest, -screen: which banks get bought (FDIC mergers and Call Reports)
    lisp_bank_backtest.py  bank-economy-panel, bank-economy-backtest: do jobs, employment and house prices foretell bank results?
    lisp_bank_screen.py   small-bank-screen, mutual-banks (small banks whose stock trades, by price to tangible book; mutual banks)
    lisp_company_screen.py  company-screen, rank-in-groups (every company whose stock trades, with its price, ratios, and ranks in its industry)
    lisp_company_screen_fmp.py  what FMP says of each stock, as the database has it, for company-screen
    lisp_company_screen_prices.py  how each stock's price has moved, from the database's weekly prices, for company-screen
    lisp_company_screen_history.py  company-screen-as-of: the screen as it would have been on a day in the past
    lisp_delisted_stocks.py  the stocks that no longer trade, for screens of days in the past: found by a job on Cloudflare that runs this file
    lisp_company_brief.py   company-brief, company-red-flags (a brief on a company you don't know, and its red flags)
    lisp_company_brief_bank.py  what the brief says of a bank, from its Call Reports to the FDIC
    lisp_fdic_facts.py    fdic-company-facts (a bank's Call Reports as the SEC's facts: three-statement-model and compare-companies from the FDIC)
    lisp_baby_bond_terms.py  baby-bond-terms (a baby bond's calls, read from its prospectus at the SEC)
    lisp_census.py        census-get, census-profile, ... (demographic and economic data from the Census)
    lisp_bls.py           bls-series, bls-local-area, ... (prices, jobs, and pay from the BLS)
    lisp_bea.py           bea-series, bea-nipa, bea-regional, ... (national and regional accounts from the BEA)
    lisp_worldbank.py     worldbank-data, worldbank-series, worldbank-search, ... (the World Bank's DataBank)
    lisp_imf.py           imf-data, imf-series, imf-indicators, imf-countries (the IMF's DataMapper)
    lisp_tastytrade.py    tastytrade-*                     (downloads from tastytrade)
    lisp_futures.py       futures-curve-fit, futures-leg-carry (a futures curve's rich, cheap, and carry)
    lisp_google.py        google-*  (send tables to a new Google spreadsheet)
    lisp_financial_model.py   three-statement-model (a company's statements, forecast by formulas, in a Google Sheet)
    lisp_financial_dcf.py     the DCF tab of three-statement-model (free cash flow, WACC, terminal value, value per share)
    lisp_financial_sensitivity.py  sensitivity-workbook, sensitivity-macro; the Sensitivity tabs (Monte Carlo macro in apps_script/)
    lisp_financial_compare.py compare-companies (companies side by side in a Google Sheet, as amounts or percentages; valuation rows; peers)
    lisp_financial_compare_valuation.py  the valuation rows at the bottom of a compare-companies sheet
    lisp_financial_peers.py   comparable-companies (stocks in the same industry, nearest in size, from ticker_industry in the database)
    lisp_financial_bank.py, lisp_financial_insurer.py, lisp_financial_asset_manager.py, lisp_financial_reit.py, lisp_financial_lender.py   the bank, insurer, asset manager, REIT, and consumer lender models of three-statement-model
    lisp_financial_credit.py  a bank model's Credit Losses and FDIC Call Reports tabs (loans by type, Base/Adverse/Severe scenarios,
                              funding, securities, commercial real estate concentration, warning signs)
    lisp_financial_equity_valuation.py  a bank's or insurer's Valuation tab (excess returns on tangible equity, price to tangible book)
    lisp_financial_quality.py the Quality and Risk tab (leverage, quality of earnings, Altman Z'', Piotroski F-score)
    lisp_schwab.py        schwab-*  (your Schwab accounts: positions, quotes, prices, orders, transactions)
    lisp_schwab_worker.py the Schwab sign-in that the Worker on Cloudflare keeps, shared with this computer
    lisp_alpha_vantage.py alpha-vantage-dividends, alpha-vantage-price, alpha-vantage-estimates  (dividends, the latest price, analysts' estimates)
    lisp_fmp.py           fmp-dividends, dividend-history, fmp-prices, fmp-earnings, fmp-price-target, fmp-profile  (Financial Modeling Prep)
    lisp_finra.py         finra-tba-prices, finra-mbs-prices, ...  (agency MBS prices reported to FINRA's TRACE); finra-corporate-market, finra-datasets; finra-short-interest
    lisp_backgammon.py    backgammon-bearoff-chance  (the exact chance of winning a backgammon end game)
    lisp_baseball.py      transition-counts, simulate-games, ...  (baseball as a chain of states, from Retrosheet)
    lisp_investment_paths.py  daily-returns, adjust-returns, dividend-schedule, bootstrap-path, option-value
                          (simulated prices of an investment, and an option's value)
    lisp_calendar.py      trading-day?, add-trading-days, trading-days-between, market-open?: the NYSE's trading days
    lisp_portfolio.py     combine-returns, bootstrap-paths, portfolio-value, covariance-matrix, mean-variance-weights, ...
    lisp_rates.py         interest-rate paths and their fit to option prices (simulate-rate-paths, calibrate-rate-model, ...), and
                          SOFR curves (sofr-*; sofr-calibration-data downloads from tastytrade)
    lisp_term_premium.py  term-premium-decomposition: Treasury yields as expected rates, convexity and a term premium
    lisp_kernel.py        the Jupyter kernel (with lisp_jupyter.py)
    lisp_notebook_files.py  file-to-notebook, set-slide-types, notebook-to-slides: notebooks as files
    lisp_jupyter_debug.py the debug REPL in Jupyter, made with ipywidgets
Each module that adds builtins lists them in a BUILTINS table at its end;
lisp_builtins.make_global_env() adds those tables to every environment.
lisp_core.py imports none of the other files, so it can be read on its own.
    macros_init.lsp, loop.lsp  the standard macros, written in Lisp
    lib/                  Lisp libraries to load: solver.lsp, template.lsp, ...
    examples/             example programs, and the data they read
    notebooks/            Jupyter notebooks that use it
    tools/                build_pool_dataset.py (Freddie Mac data -> CSV)

WHAT THE LANGUAGE SUPPORTS (full details in lisp_interpreter_reference.md; the
functions for data, charts, reports, and models are in lisp_library_reference.md, those for
investments in lisp_investment_manual.md, and those for the structured-deal (CMO) model of lib/deal.lsp
in lisp_cmo_manual.md)
  - integers, floats, strings, symbols, keywords (:name), booleans, lists
  - vectors of numbers, strings, and/or dates, #(1 2 3), backed by numpy
    arrays so a vector of millions of numbers stays compact
  - dates: (date year month day); the time now, and waiting until a
    later time (current-time, sleep-until)
  - special forms: quote, quasiquote, if, define, set!, lambda, begin,
    cond, and, or, defmacro, defstruct, with-struct, catch-error,
    unwind-protect, catch (with the throw function), block and return-from,
    breakpoint, backtrace
  - standard macros written in Lisp (macros_init.lsp): let, let*, dolist,
    dotimes, while, do, when, unless, case, setf (with push, pop, incf, and
    decf, on a variable or any place setf knows), time, assert, with-sqlite,
    with-columns, save-variables; return leaves any of the loops, and
    (return-from name value) leaves the function called name
  - loop, the Common Lisp loop macro (loop.lsp): for x in / on / across,
    counting, collect / sum / count / maximize, when / unless, return, ...
  - macro expansion is remembered, so each macro call is expanded only once
  - variadic procedures (a b . rest) and CL-style &key keyword arguments
  - macros (defmacro), with macroexpand/macroexpand-1/gensym for writing them
  - defstruct records with single inheritance (:include), call-method and call-super,
    and generic functions (defgeneric, defmethod, call-next-method)
  - tail calls that run in constant stack space (see lisp_core.py)
  - call tracing, (verbose n), and Lisp-level stack traces on errors
  - a debugger: (break f) stops when a procedure is called, a debug hook
    (set-debug-hook!) decides what to do at each stop, (break-on-error #t)
    stops where an error happens, and (abort) goes back to the top level
  - arithmetic and comparisons on whole vectors: (* balance rate), (> v 0)
  - length, map, filter, reduce, ... on lists, vectors, and strings
  - error messages that name the procedure that went wrong
  - hash tables, strings, regular expressions, sorting, trigonometry,
    pseudo-random numbers (uniform and normal)
  - format, for numbers with commas and decimals in fixed-width fields
  - fast math and statistics on whole vectors, with NaN for missing values
  - tables: filter, sort, group-by, join, and summarize columns of data,
    or look at them a row at a time (table-rows); display-table shows one
  - stratification tables: a big table cut into buckets by ranges of a
    column, with weighted averages of the others (stratify, stratify-all)
  - monthly time series, with months as plain integers
  - linear, logistic, and spline regression with any number of predictors,
    with standard errors, p-values, AUC, and lift tables
  - linear programming (the simplex method)
  - simulated prices: a block bootstrap of an investment's own daily returns, with
    its dividends (daily-returns, adjust-returns, dividend-schedule, bootstrap-path),
    and portfolios of several (combine-returns, bootstrap-paths, portfolio-value, covariance and
    mean-variance weights); what options on one are worth (option-value, option-payoffs, and lib/option_check.lsp, which
    checks a chain's prices against them); the NYSE's trading days
  - option prices: Black-Scholes-Merton, Black's formula, implied volatility,
    the Greeks, and American options by binomial tree
  - day counts (30/360, ACT/360, ACT/365, ACT/ACT), npv, irr, xnpv, xirr,
    yield, duration, convexity, and the level payment on a loan
  - charts (plot-chart and the rest), and saving them as PNG/PDF/SVG
  - reading data from SQLite, CSV files, any web API (with caching), FRED,
    and tastytrade; writing it to SQLite and CSV
  - redirect-output / reset-output, to send display output to a file
"""

import os
import sys

from lisp_core import LispAbort, LispError, VERBOSE_CALLS, format_error_report, format_lisp_traceback, set_verbose_level
from lisp_builtins import set_command_line_arguments
import lisp_runner


def run_script(path, arguments):
    """Run a script file, giving it the words after its name. A Lisp error is
    reported as the console reports it -- the chain of calls, then the message
    -- on stderr, with exit status 1. (Set LISP_PYTHON_TRACEBACK=1 to see
    Python's traceback of the interpreter too.) Any other exception is a bug
    in the interpreter: the Lisp call chain is printed, then Python's
    traceback. An (abort) ends the run, with exit status 1."""
    try:
        lisp_runner.run_file(path, arguments=arguments)
    except LispAbort:
        sys.stdout.flush()
        sys.stderr.write("Aborted.\n")
        sys.exit(1)
    except LispError as e:
        if os.environ.get("LISP_PYTHON_TRACEBACK"):
            sys.stderr.write(format_lisp_traceback(e))
            raise
        sys.stdout.flush()
        sys.stderr.write(format_error_report(e))
        sys.exit(1)
    except Exception as e:
        sys.stdout.flush()
        sys.stderr.write(format_lisp_traceback(e))
        raise


def verbose_flag_level(arg):
    """The verbosity a leading command-line flag asks for: -v / -vv / -vvv
    (levels 1-3), --verbose (level 1), or --verbose=N (N in 0-3). None if
    `arg` isn't a verbose flag at all; -1 if it is one but N is invalid."""
    if arg in ("-v", "-vv", "-vvv"):
        return len(arg) - 1
    if arg == "--verbose":
        return VERBOSE_CALLS
    if arg.startswith("--verbose="):
        text = arg[len("--verbose="):]
        return int(text) if text in ("0", "1", "2", "3") else -1
    return None


def main():
    args = sys.argv[1:]
    while args and verbose_flag_level(args[0]) is not None:
        level = verbose_flag_level(args.pop(0))
        if level < 0:
            sys.stderr.write("--verbose=N: N must be 0, 1, 2, or 3\n")
            sys.exit(2)
        set_verbose_level(level)

    if not args or args[0] == "-":
        set_command_line_arguments(args[1:])        # the words after "-"
        lisp_runner.repl()
    else:
        run_script(args[0], args[1:])


if __name__ == "__main__":
    main()
