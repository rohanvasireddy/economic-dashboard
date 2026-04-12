# =============================================================================
# visualize.R
# Loads master_data.csv and produces 5 publication-quality charts saved to
# outputs/charts/ using ggplot2.
# =============================================================================

# --- Auto-install required packages ------------------------------------------
if (!require("readr"))    install.packages("readr",    repos = "https://cloud.r-project.org")
if (!require("dplyr"))    install.packages("dplyr",    repos = "https://cloud.r-project.org")
if (!require("tidyr"))    install.packages("tidyr",    repos = "https://cloud.r-project.org")
if (!require("ggplot2"))  install.packages("ggplot2",  repos = "https://cloud.r-project.org")
if (!require("scales"))   install.packages("scales",   repos = "https://cloud.r-project.org")
if (!require("reshape2")) install.packages("reshape2", repos = "https://cloud.r-project.org")

library(readr)
library(dplyr)
library(tidyr)
library(ggplot2)
library(scales)
library(reshape2)

# --- Paths -------------------------------------------------------------------
base_dir    <- file.path(Sys.getenv("HOME"), "Desktop", "economic-dashboard")
data_path   <- file.path(base_dir, "data", "processed", "master_data.csv")
charts_dir  <- file.path(base_dir, "outputs", "charts")
dir.create(charts_dir, recursive = TRUE, showWarnings = FALSE)

# --- Load data ---------------------------------------------------------------
df <- read_csv(data_path, show_col_types = FALSE)
df$date <- as.Date(df$date)

# --- Recession shading helper ------------------------------------------------
# A reusable data frame of recession bands drawn as semi-transparent red rects.
recession_bands <- data.frame(
  xmin = as.Date(c("2007-12-01", "2020-02-01")),
  xmax = as.Date(c("2009-06-01", "2020-04-01")),
  ymin = -Inf,
  ymax =  Inf
)

recession_shade <- geom_rect(
  data = recession_bands,
  aes(xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax),
  fill = "#FF000020", color = NA, inherit.aes = FALSE
)

# Shared clean theme for all charts
theme_econ <- theme_minimal(base_size = 13) +
  theme(
    plot.title    = element_text(face = "bold", size = 15),
    plot.subtitle = element_text(color = "grey50", size = 11),
    axis.title    = element_text(size = 11),
    legend.position = "bottom"
  )

cat("Generating charts...\n\n")

# =============================================================================
# CHART 1 — time_series.png
# Faceted line chart: one panel per indicator, recession bands shaded.
# =============================================================================

# Pivot the 5 main indicators from wide to long format so ggplot can facet them
ts_long <- df %>%
  select(date, gdp, unrate, cpi, fedfunds, sentiment) %>%
  pivot_longer(-date, names_to = "indicator", values_to = "value") %>%
  filter(!is.na(value)) %>%
  mutate(indicator = recode(indicator,
    gdp      = "GDP (Real, $B)",
    unrate   = "Unemployment Rate (%)",
    cpi      = "CPI Index",
    fedfunds = "Federal Funds Rate (%)",
    sentiment = "Consumer Sentiment"
  ))

p1 <- ggplot(ts_long, aes(x = date, y = value)) +
  recession_shade +
  geom_line(color = "#2166AC", linewidth = 0.7) +
  facet_wrap(~ indicator, scales = "free_y", ncol = 1) +
  scale_x_date(date_breaks = "2 years", date_labels = "%Y") +
  labs(
    title    = "U.S. Economic Indicators (2016–2026)",
    subtitle = "Shaded areas = NBER recession periods",
    x = NULL, y = NULL
  ) +
  theme_econ +
  theme(strip.text = element_text(face = "bold", size = 10))

ggsave(file.path(charts_dir, "time_series.png"), p1,
       width = 12, height = 16, dpi = 150)
cat("  [OK] time_series.png\n")

# =============================================================================
# CHART 2 — correlation_heatmap.png
# Heatmap of pairwise correlations between all 5 indicators.
# =============================================================================

# Compute correlation matrix on complete cases
cor_data <- df %>%
  select(gdp, unrate, cpi, fedfunds, sentiment) %>%
  filter(complete.cases(.))

cor_mat  <- round(cor(cor_data), 3)

# Melt the matrix into long format: (Var1, Var2, value) rows
cor_melt <- melt(cor_mat)
names(cor_melt) <- c("Var1", "Var2", "correlation")

# Pretty labels
label_map <- c(
  gdp = "GDP", unrate = "Unemployment", cpi = "CPI",
  fedfunds = "Fed Funds Rate", sentiment = "Sentiment"
)
cor_melt$Var1 <- label_map[as.character(cor_melt$Var1)]
cor_melt$Var2 <- label_map[as.character(cor_melt$Var2)]

p2 <- ggplot(cor_melt, aes(x = Var1, y = Var2, fill = correlation)) +
  geom_tile(color = "white", linewidth = 0.5) +
  geom_text(aes(label = sprintf("%.2f", correlation)),
            size = 4.5, fontface = "bold") +
  scale_fill_gradient2(
    low  = "#D73027", mid = "white", high = "#4575B4",
    midpoint = 0, limits = c(-1, 1), name = "Correlation"
  ) +
  labs(
    title    = "Correlation Matrix — Economic Indicators",
    subtitle = "Red = negative  |  Blue = positive",
    x = NULL, y = NULL
  ) +
  theme_econ +
  theme(
    axis.text.x  = element_text(angle = 30, hjust = 1),
    panel.grid   = element_blank(),
    legend.key.width = unit(1.5, "cm")
  )

ggsave(file.path(charts_dir, "correlation_heatmap.png"), p2,
       width = 8, height = 7, dpi = 150)
cat("  [OK] correlation_heatmap.png\n")

# =============================================================================
# CHART 3 — gdp_vs_unemployment.png
# Scatter plot of GDP vs unemployment, colored by recession flag.
# =============================================================================

scatter_df <- df %>%
  filter(!is.na(gdp), !is.na(unrate)) %>%
  mutate(Period = ifelse(recession_flag == 1, "Recession", "Expansion"))

p3 <- ggplot(scatter_df, aes(x = gdp, y = unrate, color = Period)) +
  geom_point(alpha = 0.7, size = 2.5) +
  geom_smooth(method = "lm", se = TRUE, color = "#333333",
              linetype = "dashed", linewidth = 0.8) +
  scale_color_manual(values = c("Expansion" = "#2166AC", "Recession" = "#D73027")) +
  scale_x_continuous(labels = comma) +
  labs(
    title    = "GDP vs. Unemployment Rate",
    subtitle = "Each point = one month  |  Dashed line = linear trend",
    x = "Real GDP (Chained 2017 $B)",
    y = "Unemployment Rate (%)",
    color    = "Period"
  ) +
  theme_econ

ggsave(file.path(charts_dir, "gdp_vs_unemployment.png"), p3,
       width = 10, height = 7, dpi = 150)
cat("  [OK] gdp_vs_unemployment.png\n")

# =============================================================================
# CHART 4 — yearly_averages.png
# Side-by-side bar chart of average unemployment and CPI YoY% by year.
# =============================================================================

# Compute annual average for unemployment and CPI YoY change
yearly <- df %>%
  mutate(year = as.integer(format(date, "%Y"))) %>%
  group_by(year) %>%
  summarise(
    `Unemployment (%)` = round(mean(unrate, na.rm = TRUE), 2),
    `CPI YoY Change (%)` = round(mean(cpi_yoy, na.rm = TRUE), 2),
    .groups = "drop"
  ) %>%
  filter(!is.na(`CPI YoY Change (%)`)) %>%
  pivot_longer(-year, names_to = "indicator", values_to = "value")

p4 <- ggplot(yearly, aes(x = factor(year), y = value,
                          fill = indicator)) +
  geom_col(position = "dodge", width = 0.7) +
  # Label each bar with its numeric value
  geom_text(aes(label = sprintf("%.1f", value)),
            position = position_dodge(width = 0.7),
            vjust = -0.4, size = 3, fontface = "bold") +
  scale_fill_manual(values = c(
    "Unemployment (%)"    = "#2166AC",
    "CPI YoY Change (%)" = "#D73027"
  )) +
  labs(
    title = "Yearly Averages — Unemployment & Inflation",
    subtitle = "Bars show annual mean; labels show exact value",
    x = "Year", y = "Percent (%)", fill = NULL
  ) +
  theme_econ +
  theme(axis.text.x = element_text(angle = 45, hjust = 1))

ggsave(file.path(charts_dir, "yearly_averages.png"), p4,
       width = 12, height = 7, dpi = 150)
cat("  [OK] yearly_averages.png\n")

# =============================================================================
# CHART 5 — fed_vs_inflation.png
# Dual line chart: Federal Funds Rate vs CPI YoY%, shaded recession periods.
# =============================================================================

# Build a long dataframe with just the two series
fed_cpi <- df %>%
  select(date, fedfunds, cpi_yoy) %>%
  filter(!is.na(cpi_yoy)) %>%
  rename(
    `Federal Funds Rate (%)` = fedfunds,
    `CPI YoY Change (%)`     = cpi_yoy
  ) %>%
  pivot_longer(-date, names_to = "series", values_to = "value")

p5 <- ggplot(fed_cpi, aes(x = date, y = value, color = series)) +
  recession_shade +
  geom_line(linewidth = 0.9) +
  geom_hline(yintercept = 0, linetype = "dotted", color = "grey60") +
  scale_color_manual(values = c(
    "Federal Funds Rate (%)" = "#1A9850",
    "CPI YoY Change (%)"     = "#D73027"
  )) +
  scale_x_date(date_breaks = "1 year", date_labels = "%Y") +
  labs(
    title    = "Federal Funds Rate vs. CPI Inflation",
    subtitle = "Shaded areas = NBER recession periods  |  Dotted line = 0%",
    x = NULL, y = "Percent (%)", color = NULL
  ) +
  theme_econ +
  theme(axis.text.x = element_text(angle = 45, hjust = 1))

ggsave(file.path(charts_dir, "fed_vs_inflation.png"), p5,
       width = 12, height = 7, dpi = 150)
cat("  [OK] fed_vs_inflation.png\n")

# --- Final confirmation ------------------------------------------------------
saved <- list.files(charts_dir, pattern = "\\.png$")
cat(sprintf("\n%d charts saved to %s:\n", length(saved), charts_dir))
for (f in saved) cat("  •", f, "\n")
