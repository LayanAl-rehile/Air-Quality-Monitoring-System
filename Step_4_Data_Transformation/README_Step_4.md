Step 4: Data Transformation, Validation & Historical State Update

1. Overview

Step 4 focuses on transforming the raw air quality data collected from Sensor.Community V1 and V2 into a structured format, validating data quality, and updating historical records in the PostgreSQL database.

The main objectives are:

* Inspect the collected raw JSON data.
* Flatten nested JSON structures into tabular records.
* Convert measurement values into numeric formats.
* Identify missing and invalid values.
* Update historical records using UPSERT operations.
* Validate data quality after database updates.
* Generate reports documenting the transformation and validation results.

2. Project Structure

The Step 4 implementation contains the following files:

Step_4_Data_Transformation/
│
├── evidence/
│   ├── 01_raw_inspection.png
│   ├── 02_measurement_types.png
│   ├── 03_transformation.png
│   ├── 04_historical_update_validation.png
│   └── 05_unit_tests.png
│
├── reports/
│   └── data_quality_report.json
│
├── scripts/
│   ├── inspect_raw_data.py
│   ├── transform_sensor_data.py
│   ├── update_historical_data.py
│   └── validate_data_quality.py
│
├── tests/
│   └── test_transform_sensor_data.py
│
└── README_Step_4.md

The processed CSV output is saved separately in:

data/
└── processed/
    └── cleaned_sensor_measurements.csv

3. Data Inspection

Script: inspect_raw_data.py

This script examines the collected JSON files and analyzes the Sensor.Community V1 and V2 data.

The inspection includes:

* Counting the total number of records.
* Identifying available sensor types.
* Identifying measurement types and their frequencies.
* Checking the presence of expected top-level fields.
* Identifying missing fields when present.

The inspection results help understand the raw data structure and prepare it for transformation.

The script also encounters the Open-Meteo JSON file. Since this inspection script is designed for Sensor.Community list-based records, the Open-Meteo file is skipped because it has a different JSON structure.

Inspection Results

Metric	Result
JSON files found	3
Sensor.Community V1 records	38,798
Sensor.Community V2 records	17,411
Total Sensor.Community records	56,209

The inspection identified multiple sensor types and measurement types, including temperature, humidity, pressure, P1, and P2.

4. Data Transformation and Cleaning

Script: transform_sensor_data.py

The transformation script processes the raw Sensor.Community JSON files and converts nested records into a structured CSV format.

The main operations include:

1. Flattening nested JSON objects.
2. Extracting sensor and location information.
3. Converting measurement values into numeric values.
4. Validating timestamps.
5. Checking latitude and longitude ranges.
6. Identifying missing or non-numeric measurement values.
7. Assigning a data quality status to each measurement.

Two quality statuses are used:

* valid: The measurement passes the implemented validation checks.
* needs_review: The measurement contains one or more issues requiring attention.

Records requiring review are retained rather than automatically deleted.

Transformation Results

Metric	Result
Raw records processed	56,209
Measurements created	155,958
Valid measurements	155,899
Measurements needing review	59

Output file:

data/processed/cleaned_sensor_measurements.csv

5. Historical Data Update

Script: update_historical_data.py

This script updates the existing PostgreSQL database using the original Sensor.Community V1 and V2 raw JSON files.

The script performs the following operations:

* Retrieves the registered data source IDs.
* Finds or creates location records.
* Inserts or updates sensor information.
* Inserts or updates observations.
* Inserts or updates measurement records.

The SQL ON CONFLICT DO UPDATE statement is used to implement UPSERT operations.

The conflict conditions are:

* Sensors: (external_sensor_id, source_id)
* Observations: (external_record_id, source_id)
* Measurements: (observation_id, measurement_type)

This approach allows existing records to be updated instead of inserting duplicate records for the same conflict keys.

The database transaction is committed after processing the files.

Historical Update Results

Metric	Result
Records processed	56,209
Measurements upserted	155,958
Skipped records	0

The processed record count represents the number of raw records handled by the script, not necessarily the number of unique database observations.

The transformation CSV is a separate output. The historical database update reads the original raw JSON files directly.

6. Data Quality Validation

Script: validate_data_quality.py

After updating the database, a validation script executes SQL queries to evaluate the quality and consistency of the stored data.

The validation checks include:

* Total observations.
* Total measurements.
* Missing measurement values.
* Observations without locations.
* Invalid latitude values.
* Invalid longitude values.
* Negative sampling rates.
* Duplicate observations.
* Duplicate measurements.
* Sensors without sensor types.

Validation Results

Validation Check	Result	Status
Total observations	56,138	Reviewed
Total measurements	155,954	Reviewed
Missing measurement values	59	Review
Observations without location	0	PASS
Invalid latitude	0	PASS
Invalid longitude	0	PASS
Negative sampling rate	0	PASS
Duplicate observations	0	PASS
Duplicate measurements	0	PASS
Sensors without sensor type	0	PASS

The 59 missing measurement values were identified for review. They were not automatically replaced with estimated values.

The database validation reported 155,954 measurement records, compared with 155,958 measurement rows in the transformation output. These figures represent different processing stages and are reported separately. The difference of four records has not been independently explained.

Generated report:

Step_4_Data_Transformation/reports/data_quality_report.json

7. Historical Data and Idempotency

The historical update process uses UPSERT operations to maintain existing records while adding new information.

This supports idempotent processing for records that share the defined unique keys.

The database unique constraints help prevent duplicate sensors, observations, and measurements.

Repeated execution can update existing records instead of inserting duplicate records for the same conflict keys.

8. Data Quality Considerations

The transformation and validation processes address several data quality concerns:

* Missing measurement values are identified.
* Non-numeric values are handled safely.
* Invalid timestamps are flagged during transformation.
* Invalid geographic coordinates are identified.
* Duplicate records are checked in the database.
* Original raw JSON files are preserved.
* Records requiring review are retained rather than automatically deleted.

The current validation rules do not establish that every numeric measurement is physically accurate. Additional measurement-specific range checks may be implemented in future improvements.

9. Tools and Technologies

Tool / Technology	Purpose
Python	Data inspection and transformation
JSON	Raw data format
CSV	Processed data output
PostgreSQL	Relational database
Psycopg	Python database connectivity
SQL	Data insertion, UPSERT, and validation
VS Code	Development environment
unittest	Automated unit testing

10. Automated Unit Testing

Test file: tests/test_transform_sensor_data.py

Automated unit tests were implemented using Python’s built-in unittest framework to verify the data transformation functions.

The tests cover:

* Numeric value conversion.
* Valid and invalid timestamp handling.
* Flattening nested JSON records.
* Valid measurement classification.
* Handling non-numeric measurement values.
* Detecting invalid geographic coordinates.

Test Results

Metric	Result
Total tests	7
Passed tests	7
Failed tests	0
Errors	0

All seven unit tests passed successfully.

These tests verify the main transformation and validation functions. They do not represent a complete integration test of the PostgreSQL database or the entire pipeline.

11. Conclusion

Step 4 implemented the data inspection, transformation, cleaning, historical update, and validation processes for the Air Quality Monitoring System.

The collected Sensor.Community V1 and V2 data was transformed into structured measurement records and updated in PostgreSQL using UPSERT operations.

The transformation process created 155,958 measurement rows, while the database validation reported 155,954 stored measurement records.

The validation results identified 59 missing measurement values, while the implemented checks reported no duplicate observations, duplicate measurements, invalid coordinates, or missing observation locations.

The processed CSV file, JSON validation report, execution evidence, and successful unit test results provide documentation of the implemented data transformation and quality validation processes.

Overall, Step 4 provides a structured and repeatable process for preparing air quality data for the next stages of analytics and visualization.