# Rain, Tips & Taxis

**Do New Yorkers tip more when it rains?** An end-to-end AWS data pipeline, built on a small budget, to answer one question with a year of NYC taxi trips (about 48 million rides in 2025) and hourly weather.

This repo holds the code for the blog series at [anoopchandran.dev](https://www.anoopchandran.dev/journal), one folder per post. All seven posts are published.

## How the data moves

```
Internet ──Lambda──▶ bronze/ ──Glue job──▶ silver/ ──Glue job──▶ gold/ ──COPY──▶ Redshift
 (TLC, Open-Meteo)   raw files   (Spark)    clean files  (Spark)    star schema       warehouse
                         │                      │                      │
                         └──── Athena queries all three (tables in the Glue Data Catalog) ────┘
```

Everything lives in one S3 bucket, with a folder per layer:

| Step | Tool | What happens |
|---|---|---|
| Internet → **bronze** | AWS Lambda | Downloads the raw files as they are: monthly taxi Parquet from the NYC TLC, hourly weather JSON from Open-Meteo, and the taxi zone CSV. |
| bronze → **silver** | AWS Glue (Spark) | `silver_taxi` cleans one month of trips: types, bad rows dropped, every dropped row counted by rule. `silver_weather` flattens the weather into one row per hour, in New York time. |
| silver → **gold** | AWS Glue (Spark SQL) | `gold_star_schema` builds a star schema around the question: a trip fact table, weather, zone, date and payment dimensions, and an hourly summary. |
| gold → **warehouse** | Redshift `COPY` | Loads the gold tables into Redshift Serverless for fast, repeated queries. |
| any layer | Athena | Reads the files in place through tables in the Glue Data Catalog (`nyc_bronze`, `nyc_silver`, `nyc_gold`). Used for checks; it moves no data. |

## Folders

| Folder | Post | Contents |
|---|---|---|
| [`part-1-ingestion`](part-1-ingestion) | [Part 1: Ingestion](https://www.anoopchandran.dev/journal/rain-tips-taxis-part-1-taxi-rides-into-s3-with-lambda) | Lambda functions for taxi, weather and zones, a backfill script, a local runner and a test, plus the bronze Athena tables |
| [`part-2-silver`](part-2-silver) | [Part 2: Cleaning with Glue](https://www.anoopchandran.dev/journal/rain-tips-taxis-part-2-cleaning-messy-data-with-glue) | The two silver Glue jobs, a script to run them locally in AWS's Glue Docker image, and the silver Athena tables |
| [`part-3-gold`](part-3-gold) | [Part 3: A star schema](https://www.anoopchandran.dev/journal/rain-tips-taxis-part-3-star-schema-around-one-question) | The gold Glue job, the gold Athena tables, and the Trino setup used to cross-check the SQL |
| [`part-4-redshift`](part-4-redshift) | [Part 4: Redshift Serverless](https://www.anoopchandran.dev/journal/rain-tips-taxis-part-4-redshift-serverless-without-the-scary-bill) | Create the gold tables in Redshift Serverless, load them with `COPY`, and check the counts |
| [`part-5-chatbot`](part-5-chatbot) | [Part 5: Plain-English questions with Bedrock](https://www.anoopchandran.dev/journal/rain-tips-taxis-part-5-asked-my-warehouse-in-plain-english) | `kb_ask.py`: ask the Bedrock structured knowledge base for the SQL, or for a full answer |
| [`part-6-answer`](part-6-answer) | [Part 6: The answer and the final bill](https://www.anoopchandran.dev/journal/rain-tips-taxis-part-6-so-do-new-yorkers-tip-more-in-the-rain) | `answer.py`: the tip comparison with every check (spoilers) |
| [`explore.py`](explore.py) | | Browse every layer locally with SQL (DuckDB), read-only |

## Running it

**On AWS:** each script's docstring lists its parameters. The Glue jobs take `--BASE s3://your-bucket` (plus `--YEAR` and `--MONTH` for silver). The `.sql` files are run one statement at a time in the Athena query editor; replace `rain-tips-taxis-yourname` with your bucket.

**On a laptop, for free:** the Glue scripts run unchanged in AWS's Glue 5 Docker image with `--BASE file:///data`, against a folder laid out like the bucket (`~/rain-tips-taxis-data`). See `part-2-silver/run_local.sh` and `part-3-gold/run_local.sh`. Test locally first: Glue bills for every run, including the ones that fail on a typo.

## Data sources

- [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), yellow taxi trips for 2025
- [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api), hourly weather for New York City

## License

[MIT](LICENSE)
