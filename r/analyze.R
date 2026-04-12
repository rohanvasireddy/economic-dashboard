# =============================================================================
# analyze.R
# Loads the cleaned master dataset, computes summary statistics, a correlation
# matrix, and a linear regression. All results are printed and saved to a text
# file in outputs/reports/.
# =============================================================================

# --- Auto-install required packages if missing -------------------------------
if (!require("readr"))    install.packages("readr",    repos = "https://cloud.r-project.org")
if (!require("dplyr"))    install.packages("dplyr",    repos = "https://cloud.r-project.org")
if (!require("corrplot")) install.packages("corrplot", repos = "https://cloud.r-project.org")

library(readr)
library(dplyr)
library(corrplot)

# --- Paths -------------------------------------------------------------------
base_dir <- file.path(Sys.getenv("HOME"), "Desktop", "economic-dashboard")

data_path   <- file.path(base_dir, "data", "processed", "master_data.csv")
report_path <- file.path(base_dir, "outputs", "reports", "analysis_summary.txt")
dir.create(dirname(report_path), recursive = TRUE, showWarnings = FALSE)

# Open a connection so every print() below also writes to the file
sink(report_path, split = TRUE)   # split=TRUE echoes to console as well

cat("=============================================================\n")
cat("ECONOMIC DASHBOARD — ANALYSIS SUMMARY\n")
cat(format(Sys.time(), "%Y-%m-%d %H:%M:%S"), "\n")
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
cat("CORRELATION MATRIX (pairwise, complete observations)\n")
cat("=============================================================\n\n")

cor_matrix <- cor(indicators, use = "complete.obs")
print(round(cor_matrix, 4))
cat("\n")

# Plain-English interpretation of the strongest correlations
cat("--- Key takeaways ---\n")
cat("GDP vs CPI       :", round(cor_matrix["gdp",      "cpi"],      3),
    "— as the economy grows, prices tend to rise together.\n")
cat("GDP vs Sentiment :", round(cor_matrix["gdp",      "sentiment"],3),
    "— consumers feel better when the economy is larger/stronger.\n")
cat("UNRATE vs GDP    :", round(cor_matrix["unrate",   "gdp"],      3),
    "— inverse: higher GDP typically pairs with lower unemployment.\n")
cat("FEDFUNDS vs CPI  :", round(cor_matrix["fedfunds", "cpi"],      3),
    "— the Fed tends to raise rates when inflation is higher.\n\n")

# =============================================================================
# STEP 4 — LINEAR REGRESSION: unrate ~ gdp + cpi + fedfunds
# We model unemployment as a function of economic output, prices, and rates.
# This helps quantify which macro variable most influences joblessness.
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

cat("\n--- Plain-English interpretation ---\n")
coefs <- coef(summary(model))

# GDP coefficient
gdp_coef <- round(coefs["gdp", "Estimate"], 6)
gdp_p    <- round(coefs["gdp", "Pr(>|t|)"], 4)
cat(sprintf(
  "GDP       : Each $1B increase in real GDP is associated with a %.6f pp\n            change in unemployment (p=%.4f).\n",
  gdp_coef, gdp_p))

# CPI coefficient
cpi_coef <- round(coefs["cpi", "Estimate"], 4)
cpi_p    <- round(coefs["cpi", "Pr(>|t|)"], 4)
cat(sprintf(
  "CPI       : A one-unit rise in the CPI index associates with a %.4f pp\n            change in unemployment (p=%.4f).\n",
  cpi_coef, cpi_p))

# FEDFUNDS coefficient
fed_coef <- round(coefs["fedfunds", "Estimate"], 4)
fed_p    <- round(coefs["fedfunds", "Pr(>|t|)"], 4)
cat(sprintf(
  "FEDFUNDS  : A 1pp rise in the fed funds rate associates with a %.4f pp\n            change in unemployment (p=%.4f).\n",
  fed_coef, fed_p))

# R-squared
r2 <- round(summary(model)$r.squared, 4)
cat(sprintf(
  "\nR-squared : %.4f — these three variables explain %.1f%% of the variance\n            in unemployment over the period.\n",
  r2, r2 * 100))

cat("\n=============================================================\n")
cat("END OF REPORT\n")
cat("=============================================================\n")

# Close the sink — stops writing to the file
sink()

cat("\nReport saved to:", report_path, "\n")
