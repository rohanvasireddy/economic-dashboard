# =============================================================================
# analyze.R
# Loads the cleaned master dataset, computes summary statistics, a correlation
# matrix, and a linear regression. All results are printed and saved to a text
# file in outputs/reports/.
# =============================================================================

library(readr)
library(dplyr)

# Resolve the project from the script when invoked via Rscript.
script <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
base_dir <- if (length(script)) {
  dirname(dirname(normalizePath(sub("^--file=", "", script[1]))))
} else {
  getwd()
}
data_path   <- file.path(base_dir, "data", "processed", "master_data.csv")
report_path <- file.path(base_dir, "outputs", "reports", "analysis_summary.txt")
dir.create(dirname(report_path), recursive = TRUE, showWarnings = FALSE)

# Open a connection so every print() below also writes to the file
sink(report_path, split = TRUE)   # split=TRUE echoes to console as well

cat("=============================================================\n")
cat("ECONOMIC DASHBOARD — ANALYSIS SUMMARY\n")
cat("Archived FRED observations. Quarterly GDP repeats within its quarter only.\n")
cat("=============================================================\n\n")

# =============================================================================
# STEP 1 — LOAD DATA
# =============================================================================
cat("Loading master_data.csv...\n\n")
df <- read_csv(data_path, show_col_types = FALSE)

# Work with the 5 main indicator columns only
indicators <- df %>% select(gdp, unrate, cpi, fedfunds, sentiment)

cat("Rows loaded :", nrow(df), "\n")
cat("Date range  :", as.character(min(df$date)), "to", as.character(max(df$date)), "\n\n")

# =============================================================================
# STEP 2 — SUMMARY STATISTICS
# Print min, max, mean, median, and standard deviation for each indicator.
# =============================================================================
cat("=============================================================\n")
cat("SUMMARY STATISTICS (5 main indicators)\n")
cat("=============================================================\n\n")

# Drop rows with NA before computing stats (quarterly GDP leaves monthly NAs)
stats <- indicators %>%
  summarise(across(everything(), list(
    min    = ~round(min(.,    na.rm = TRUE), 3),
    max    = ~round(max(.,    na.rm = TRUE), 3),
    mean   = ~round(mean(.,   na.rm = TRUE), 3),
    median = ~round(median(., na.rm = TRUE), 3),
    sd     = ~round(sd(.,     na.rm = TRUE), 3)
  )))

# Reshape to a readable long table: indicator x stat
for (ind in c("gdp", "unrate", "cpi", "fedfunds", "sentiment")) {
  cat(sprintf("%-12s  min=%-10s max=%-10s mean=%-10s median=%-10s sd=%s\n",
    toupper(ind),
    stats[[paste0(ind, "_min")]],
    stats[[paste0(ind, "_max")]],
    stats[[paste0(ind, "_mean")]],
    stats[[paste0(ind, "_median")]],
    stats[[paste0(ind, "_sd")]]
  ))
}
cat("\n")

# =============================================================================
# STEP 3 — CORRELATION MATRIX
# Shows how strongly each pair of indicators moves together.
# Values range from -1 (perfect inverse) to +1 (perfect co-movement).
# =============================================================================
cat("=============================================================\n")
cat("CORRELATION MATRIX (complete months across all five series)\n")
cat("=============================================================\n\n")

cor_matrix <- cor(indicators, use = "complete.obs")
print(round(cor_matrix, 4))
cat("\n")

cat("Complete months used for correlations:", sum(complete.cases(indicators)), "\n")
cat("The matrix compares levels. CPI measures the price index here.\n")
cat("A negative correlation means the two series tended to move in opposite directions.\n")
cat("Common trends and repeated quarterly values limit the interpretation.\n\n")

# =============================================================================
# STEP 4 — LINEAR REGRESSION: unrate ~ gdp + cpi + fedfunds
# We model unemployment as a function of economic output, prices, and rates.
# The model describes contemporaneous relationships within this snapshot.
# =============================================================================
cat("=============================================================\n")
cat("LINEAR REGRESSION: unrate ~ gdp + cpi + fedfunds\n")
cat("=============================================================\n\n")

# Remove rows with any NA in the variables we need
reg_df <- df %>%
  select(unrate, gdp, cpi, fedfunds) %>%
  filter(complete.cases(.))

model <- lm(unrate ~ gdp + cpi + fedfunds, data = reg_df)
print(summary(model))

cat("\nModel sample:", nobs(model), "complete months.\n")
cat(sprintf("The model accounts for %.1f%% of the in-sample variation in unemployment.\n",
            100 * summary(model)$r.squared))
cat("The coefficients describe associations in levels. Trends, serial dependence and\n")
cat("repeated quarterly GDP values limit inference from conventional standard errors.\n")
cat("These estimates do not establish policy effects or forecast accuracy.\n")
cat("\n=============================================================\n")
cat("END OF REPORT\n")
cat("=============================================================\n")

# Close the sink — stops writing to the file
sink()
writeLines(trimws(readLines(report_path), which = "right"), report_path)

cat("\nReport saved to:", report_path, "\n")
