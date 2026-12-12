
import pandera.pandas as pa


# Required columns in the transformed measurement dataset
REQUIRED_COLUMNS = [
    "record_id",
    "sensor_id",
    "timestamp",
    "sampling_rate",
    "latitude",
    "longitude",
    "altitude",
    "country",
    "sensor_type",
    "manufacturer",
    "measurement_id",
    "measurement_type",
    "measurement_value",
    "source_version",
    "source_filename",
    "quality_status",
    "quality_issues",
]


measurement_schema = pa.DataFrameSchema(
    {
        column: pa.Column(nullable=True)
        for column in REQUIRED_COLUMNS
    },
    checks=[
        # Only Germany records are allowed in Step 4 output.
        pa.Check(
            lambda df: df["country"].eq("DE").all(),
            error="Dataset contains records outside Germany.",
        ),

        # Quality status must be valid or needs_review.
        pa.Check(
            lambda df: df["quality_status"].isin(
                ["valid", "needs_review"]
            ).all(),
            error="Invalid or missing quality_status value.",
        ),

        # Quality issues must not be null.
        pa.Check(
            lambda df: df["quality_issues"].notna().all(),
            error="quality_issues cannot be null.",
        ),

        # Valid records must have no issues.
        # Records requiring review must describe at least one issue.
        pa.Check(
            lambda df: (
                (
                    df["quality_status"].eq("valid")
                    & df["quality_issues"].eq("")
                )
                |
                (
                    df["quality_status"].eq("needs_review")
                    & df["quality_issues"].ne("")
                )
            ).all(),
            error="quality_status does not match quality_issues.",
        ),

        # Source version must be V1 or V2.
        pa.Check(
            lambda df: df["source_version"].isin(
                ["V1", "V2"]
            ).all(),
            error="Invalid or missing source_version.",
        ),

        # Source filename must be available.
        pa.Check(
            lambda df: (
                df["source_filename"].notna()
                & df["source_filename"].astype(str).str.strip().ne("")
            ).all(),
            error="source_filename cannot be null or empty.",
        ),
    ],
    strict=True,
    coerce=False,
)
