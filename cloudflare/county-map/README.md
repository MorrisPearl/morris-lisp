# County map

A web page: a map of the United States' counties, colored by the statistic chosen in a menu, with a slider over the years that statistic has.
It looks like the map `plot-county-map` draws in the Lisp interpreter, and needs nothing but a browser.

<https://county-map.morris-pearl.workers.dev>

Anyone who has the address can use it. There is no password, and nothing on it is private.

| Menu | From | Years |
|---|---|---|
| Census: the common statistics, and any variable of the American Community Survey's detailed tables | the Census Bureau's API (the Worker has the key) | 2009 on, as each was asked |
| House value and its change | Zillow, from the `house-prices` database | 2000 on |
| Unemployment rate, jobs, weekly pay | BLS, from the `local-economy` database | 2000 or 2001 on |
| Deposits and branches of banks | FDIC Summary of Deposits | 1994 on |
| Federal contracts, grants, and all awards, per resident | USAspending.gov (federal money only) | fiscal 2008 on |
| Temperature (average, daily high, daily low) and precipitation | NOAA nClimDiv (not Hawaii or Puerto Rico) | 1895 on, complete years |

The county borders can be turned off, and the congressional districts' borders turned on (the 120th Congress's, from the Census Bureau's
TIGER files; the same lines whatever year is shown). State lines are always drawn, and a county's tooltip is the same either way.

Checkboxes add cities and major airports (Natural Earth), major military bases (the Census Bureau's file of military installations: those of
100 square kilometers or more, and a few small ones with very many people) and American Indian reservations (the Census Bureau's boundaries,
without its statistical areas).

Federal spending is by place of performance, divided by one recent population for every year. Grants to states are booked in the capital's county
and Medicare payments in the insurer's, so grants and all awards show those more than where the money is finally spent. There is no comparable free
county series of state and local spending: the Census's Census of Governments has each government's finances only every five years.

Under the slider is the country's figure for the year: the source's own national number (so a median is the national median, not an average of the
counties'). The Census's leaves out Puerto Rico, NOAA's is for the 48 contiguous states, and the FDIC's adds up every branch.

Under the names of the color bar's ends are the highest and lowest values of any county in any year. The federal spending maps start on a log
scale.

The colors are on one scale for all the years of a statistic, which ends at the 1st and 99th percentiles of the county-year values
(`public/scale.js`); a statistic with values on both sides of zero, such as the change in house values, is red below zero and blue above, the same distance each way. In a county's tooltip is its name and value. Dollar amounts are not adjusted for
inflation. The profile (`DP`) and subject (`S`) tables of the survey are not in the menu; "as a percent of the table's total" gives percents of a
detailed table's counts.

The map is SVG, so it stays sharp as it is zoomed (buttons, dragging, or a pinch on a trackpad; the outlines themselves are the Census's 1:20,000,000
ones, so they look coarse close up). Symbols, names and lines keep their size on the screen. The map fills what height of the window the controls leave, and can be zoomed out to half that.

"adjust dollars for inflation" puts dollar statistics in the dollars of the latest year, using the BLS's Consumer Price Index (CPI-U), each year's
average of its months.

"save SVG" downloads the same as a scalable SVG file, of the paper's size, with the county tooltips.

"save image" downloads what is on the screen as a PNG laid out for the chosen paper (8.5 × 11 inches sideways unless another is chosen), with its
dots per inch recorded, so that it prints at that size.

## How it works

`src/index.js` answers `/api/data?source=…&name=…` with the statistic for every county and year, and `/api/catalog` with the Census's variables. Each
answer is made from its source the first time it is asked for, then kept in the R2 bucket `county-map-cache` until it is too old (a day for Zillow and
BLS, which `schwab-updater` loads; 7 to 30 days for the others). So no job has to run to keep it current, and anything in the bucket can be deleted.

The page is `public/index.html` and `public/map.js`, plain JavaScript. `public/shapes.json` has the outlines, made by `build_shapes.py` from the same
boundary files and projection as `plot-county-map`, and the cities, airports, bases and reservations; run it again only if those change.

## Changing and deploying it

```bash
npm test
```

```bash
npx wrangler deploy
```

The Census and BLS keys are the Worker's secrets. To set them from the credentials file:

```bash
./set-secrets.sh /path/to/credentials.json
```

If you change the form of the answers, change `CACHE_VERSION` in `src/index.js`, so that old ones are not used.
