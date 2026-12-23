How the strategy was chosen (2026-11-23). Run locally; needs ~/clones/trader-skill and .local/sec_user_agent.

1. `python3 scripts/research/fetch_gurus.py` caches the top 10 holdings of every 13F since 2015 for the 23 filers in trader-copycat's filers.json, plus prices, in .local/learn/gurus.
2. `EXCL=GME python3 scripts/research/families.py` tests every strategy family walk-forward (settings picked on the 4 years before each test year).
3. `EXCL=GME python3 scripts/research/stress.py` (also with `Y0=2020` or `COSTV=0.003`) stress-tests the chosen strategy. Its 2021+ output is what data/strategy.json shows.

Round 9 (2026-12-23), `allstock.py`: versions that never hold T-bills (1x floor). Chosen: guard holds 1x QQQ.

Round 10 (2026-12-23), stock picks inside the Nasdaq 100:
1. `python3 scripts/research/fetch_ndx.py` caches QQQ's SEC holdings filings (annual 2004-2018, quarterly N-PORT since 2019).
2. `python3 scripts/research/ndx_members.py` turns them into members by date and tickers (Yahoo search plus a hand list).
3. `python3 scripts/research/fetch_px.py` caches adjusted daily closes for every member found.
4. `picks.py` tests momentum picks against QQQ and an equal-weight control; `picks_wf.py` chooses the version walk-forward;
   `picks_lev.py` adds the live leverage rule (picks + TQQQ) and with `page` writes data/strategy.json.

Round 11 (2026-12-23): `improve.py` tests a fixed list of upgrades on 2005-2015 and 2016-2026 separately and measures the missing-company bias (about 3 to 5 points a year on the stock-picking part, against QQEW); `improve2.py` stress-tests the winner. Chosen: a pick stays until it leaves the top 20.

Round 12 (2026-12-23), complete data. Run in order: `ndx_full.py` (every member row, replaces ndx_members.py's lists), `fetch_dead.py`, `build_px.py` (needs
Kaggle marketneutral/quandl-wiki-prices-us-equites as .local/learn/wiki/wiki.zip, or the cached wiki_part.json), then `improve.py`, `improve2.py`, `picks_wf.py`, `final_check.py`.
All picks tests now read px_full.json. Result: rule with picks 26.3%/yr vs 24.8% on QQQ since 2005 (2005-15: 11.7 vs 14.0; 2016-26: 42.8 vs 36.8). Rule unchanged.
