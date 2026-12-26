# What drove the increase in commercial electricity revenue?

U.S. commercial electricity revenue rose **$15.90 billion (8.59%)** in 2025. Higher average revenue per megawatt-hour accounted for **66.5%** of that gain. In Texas, sales volume accounted for **97.8%** of the increase. A forecast built around national price trends would miss the main question in Texas. Can that additional demand persist?

![Power BI breakdown of the 2025 revenue increase by month and region. Volume contributed more than price only in January.](previews/revenue-drivers.png)

| Market | Revenue change | Price effect | Volume effect |
|:--|--:|--:|--:|
| United States | $15,903.3M | $10,570.4M | $5,332.9M |
| New York | $1,799.1M | $1,586.1M | $213.0M |
| Texas | $915.1M | $19.9M | $895.2M |
| Pennsylvania | $754.6M | $551.4M | $203.3M |

Dollar amounts are nominal. Components are rounded separately. The three states are examples from the national total.

## Explore the results

- **Power BI Desktop** — Download and extract the entire repository. Open [Revenue.pbip](powerbi/Revenue.pbip) and select **Refresh now** or **Home → Refresh**. The initial blank cards reflect an empty local cache. The model contains its own snapshot and requires no external data credentials.
- **Browser** — Open the downloaded [dashboard.html](dashboard.html) locally. Select Pennsylvania or click a state in the ranking, then switch quarters to see how its mix changes. This standalone companion uses the same observations and runs offline.

On **Revenue drivers**, compare the monthly bars. January is the one month in which volume contributes more than price nationally. On **State comparison**, sort by change and compare New York with Texas. Both markets grew, but a pricing analyst would start with realized rates and customer mix in New York, while a demand planner would start with MWh in Texas. Filters are separate on each Power BI page.

![Power BI state comparison sorted by revenue change. New York leads with $1.80 billion in growth, mostly from price. Texas grew by $915 million, mostly from volume.](previews/state-comparison.png)

## Why calculate the effects by state and month?

A national average price can rise when more electricity is sold in expensive states, even if every state's price holds steady. Matching each state and calendar month across years keeps those changes in sales mix from being mistaken for price changes within a market.

For each pair, let **Q** be MWh sold and **P** be revenue divided by Q. The two possible orders for changing price and volume assign their interaction differently. Averaging the two orders gives each effect half the interaction.

- **Price effect** = (P₂₅ − P₂₄) × (Q₂₅ + Q₂₄) / 2
- **Volume effect** = (Q₂₅ − Q₂₄) × (P₂₅ + P₂₄) / 2

The DAX measures use `SUMX` over matched rows. Slicers filter the Sales table through Market and CalendarMonth. The report sums effects before rounding and computes headline prices as total dollars divided by total MWh. The **Unexplained** card shows the residual in dollars. The full-year result is $0.00.

Average price includes billing structure and customer mix within each state and month. These data alone cannot isolate a tariff change, explain demand growth, or establish profitability. The accounting identity checks the arithmetic. Measurement error and later EIA revisions remain possible.

## Data and checks

Source — U.S. Energy Information Administration, [Form EIA-861M, sales to ultimate customers](https://www.eia.gov/electricity/data/eia861m/), final monthly observations for [2024](https://www.eia.gov/electricity/data/eia861m/archive/xls/sales_ult_cust_2024.xlsx) and [2025](https://www.eia.gov/electricity/data/eia861m/archive/xls/sales_ult_cust_2025.xlsx), accessed December 2026. [EIA reuse policy](https://www.eia.gov/about/copyrights_reuse.php).

The [snapshot](data/commercial.csv) pairs 51 geographies (50 states plus D.C.) and 12 months for 612 rows. The last two digits in each metric name indicate the year. Revenue is in dollars, converted from thousands, and volume is in MWh. Only commercial state totals enter the fact table. Utility detail would double-count the subtotals. The separate U.S. rows provide 48 independent checks across the two metrics and 24 months.

## Rebuild

Python 3.12, standard library only. Run from the project root with Desktop closed. The build rewrites the generated report, model and HTML, so make design changes in [build.py](build.py) and [preview.html.in](preview.html.in).

```sh
python build.py
python -m unittest -v
```

To repeat the source audit, download both linked workbooks into a separate folder as `2024.xlsx` and `2025.xlsx`. Run `python prepare.py /path/to/folder` before rebuilding. The loader checks file hashes, year, final status, unique keys, coverage, positive quantities and national totals. A changed source hash requires review.

The optional `node check_preview.cjs` runs the companion script with simulated controls for 280 geographic and period selections. To check the native report, refresh in Desktop, open the second page and compare the full-year $15,903.3M change with $3,487.9M for Q1. Clear the selection to restore the annual results.

## My role

I started this Power BI project to add an interactive business dashboard to my statistics portfolio. I guided the work through prompts and feedback, using AI to select the data, design the analysis and build, test and document the report.
