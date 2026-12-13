# =============================================================================
# 校園餐費與營養選擇：預算限制下的餐點組合比較（R；計算用 base R，畫圖用 ggplot2）
#
# 輸入   data/processed/meals_clean.csv、settings.csv（由 python/clean.py 產生）
# 輸出   output/combos_all.csv        所有同店組合（主餐 + 可選配餐 + 可選飲品）
#        output/top_combos.csv        預算內排名前 N 的組合，含模擬區間
#        output/pareto.csv            價格 vs 蛋白質的 Pareto 前緣
#        output/budget_curve.csv      各店在不同預算下可達到的最高蛋白質
#        output/rank_stability.csv    蒙地卡羅：資料誤差下仍留在前 N 名的機率
#        output/*.png                 圖表（ggplot2）
#
# 需要套件  ggplot2：第一次使用前在 R 執行 install.packages("ggplot2")
#
# 執行   Rscript R/compare.R --budget=150 --exclude=beef,spicy --top=10 --sims=2000 --rank=protein_per_100
#   --rank 可用：protein_per_100（每 100 元蛋白質，預設）、protein（預算內蛋白質最多）
#   --exclude 可用：beef pork spicy seafood meat（meat = 只留無肉品項）
#
# 結果只是「在已知資料與假設下」的選擇輔助，不代表任何健康或醫療效果。
# =============================================================================

# 讓中文在任何系統語系下都能正確讀寫
invisible(Sys.setlocale("LC_CTYPE", if (.Platform$OS.type == "windows") "Chinese (Traditional)_Taiwan.utf8" else "C.UTF-8"))

if (!requireNamespace("ggplot2", quietly = TRUE)) {
  stop('畫圖需要 ggplot2 套件，請先在 R 執行：install.packages("ggplot2")', call. = FALSE)
}
suppressPackageStartupMessages(library(ggplot2))

args <- commandArgs(trailingOnly = TRUE)
get_arg <- function(name, default) {
  hit <- grep(paste0("^--", name, "="), args, value = TRUE)
  if (length(hit) == 0) default else sub(paste0("^--", name, "="), "", hit[1])
}

script_dir <- local({
  f <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(f) == 0) "R" else dirname(normalizePath(f))
})
root <- normalizePath(file.path(script_dir, ".."))
proc <- file.path(root, "data", "processed")
out  <- file.path(root, "output")
dir.create(out, showWarnings = FALSE)

# 輸出 CSV：UTF-8 並在檔頭加上 BOM，Excel 直接雙擊開啟時中文才不會變亂碼
write_csv_utf8 <- function(df, path) {
  con <- file(path, open = "w", encoding = "UTF-8")
  on.exit(close(con))
  cat("\ufeff", file = con)
  utils::write.csv(df, con, row.names = FALSE)
}

settings <- read.csv(file.path(proc, "settings.csv"), fileEncoding = "UTF-8-BOM", stringsAsFactors = FALSE)
setting <- function(k) settings$value[settings$key == k]

BUDGET  <- as.numeric(get_arg("budget", setting("budget")))
TOP_N   <- as.integer(get_arg("top", 10))
SIMS    <- as.integer(get_arg("sims", 2000))
SEED    <- as.integer(get_arg("seed", 115))
RANK_BY <- get_arg("rank", setting("rank_by"))
if (!RANK_BY %in% c("protein_per_100", "protein")) stop("--rank 只接受 protein_per_100 或 protein")
EXCLUDE <- strsplit(get_arg("exclude", ""), ",")[[1]]
EXCLUDE <- EXCLUDE[EXCLUDE != ""]
valid_ex <- c("beef", "pork", "spicy", "seafood", "meat")
if (!all(EXCLUDE %in% valid_ex)) stop("--exclude 只接受：", paste(valid_ex, collapse = ", "))
if (is.na(BUDGET) || BUDGET <= 0) stop("--budget 必須是正數")

# ----------------------------------------------------------------- 讀資料
meals <- read.csv(file.path(proc, "meals_clean.csv"), fileEncoding = "UTF-8-BOM", stringsAsFactors = FALSE)
for (b in c("usable", "beef", "pork", "spicy", "seafood", "meatless", "is_estimated"))
  meals[[b]] <- as.logical(meals[[b]])
m <- meals[meals$usable, ]
m$id <- seq_len(nrow(m))
cat(sprintf("可用品項 %d / %d\n", nrow(m), nrow(meals)))

excluded_item <- function(d) {
  bad <- rep(FALSE, nrow(d))
  for (t in setdiff(EXCLUDE, "meat")) bad <- bad | d[[t]]
  if ("meat" %in% EXCLUDE) bad <- bad | !d$meatless
  bad
}
m$excluded <- excluded_item(m)

# ----------------------------------------------------------------- 產生組合
# 規則：同一家店，1 個主餐 + 0~1 個配餐 + 0~1 個飲品。
build_combos <- function(m) {
  rows <- list()
  for (s in unique(m$store)) {
    d <- m[m$store == s, ]
    mains  <- d$id[d$role == "main"]
    sides  <- c(0, d$id[d$role == "side"])
    drinks <- c(0, d$id[d$role == "drink"])
    if (length(mains) == 0) next
    g <- expand.grid(main = mains, side = sides, drink = drinks)
    g$store <- s
    rows[[s]] <- g
  }
  do.call(rbind, rows)
}
combos <- build_combos(m)
rownames(combos) <- NULL

idx_mat <- as.matrix(combos[, c("main", "side", "drink")])

# 把品項值加總成組合值；0 代表沒有選
sum_by_combo <- function(v) {
  v0 <- c(0, v)                                # 位置 1 = 「沒選」
  v0[idx_mat[, 1] + 1] + v0[idx_mat[, 2] + 1] + v0[idx_mat[, 3] + 1]
}
any_by_combo <- function(flag) {
  f0 <- c(FALSE, flag)
  f0[idx_mat[, 1] + 1] | f0[idx_mat[, 2] + 1] | f0[idx_mat[, 3] + 1]
}
name_of <- function(i) ifelse(i == 0, "", m$item[pmax(i, 1)])

combos$label <- apply(idx_mat, 1, function(ix) paste(m$item[ix[ix > 0]], collapse = " + "))
combos$price     <- sum_by_combo(m$price)
combos$kcal      <- sum_by_combo(m$kcal)
combos$protein_g <- sum_by_combo(m$protein_g)
combos$protein_per_100 <- combos$protein_g / combos$price * 100
combos$excluded  <- any_by_combo(m$excluded)
combos$has_estimate <- any_by_combo(m$is_estimated)
combos$price_from_delivery <- any_by_combo(m$price_type == "外送平台")

write_csv_utf8(combos, file.path(out, "combos_all.csv"))
cat(sprintf("組合總數 %d（%d 家店）\n", nrow(combos), length(unique(combos$store))))

# ----------------------------------------------------------------- 預算內排名
# protein_per_100：每 100 元可得蛋白質（CP 值）；protein：預算內蛋白質總量最多
rank_combos <- function(price, protein, feasible, n) {
  if (RANK_BY == "protein") {
    score <- ifelse(feasible, protein, -Inf)
    ord <- order(-score, price)               # 同分時取較便宜者
  } else {
    score <- ifelse(feasible, protein / price * 100, -Inf)
    ord <- order(-score, -protein)            # 同分時取蛋白質較多者
  }
  head(ord[is.finite(score[ord])], n)
}
feasible <- combos$price <= BUDGET & !combos$excluded
top_idx <- rank_combos(combos$price, combos$protein_g, feasible, TOP_N)
cat(sprintf("預算 %g 元、排除 [%s]、排序 %s：可行組合 %d 個\n",
            BUDGET, paste(EXCLUDE, collapse = ","), RANK_BY, sum(feasible)))

write_csv_utf8(data.frame(budget = BUDGET, rank_by = RANK_BY, exclude = paste(EXCLUDE, collapse = ","), top = TOP_N,
                     sims = SIMS, seed = SEED, r_version = R.version.string, run_at = format(Sys.time())),
          file.path(out, "run_info.csv"))

# ----------------------------------------------------------------- Pareto 前緣
# 在所有可行組合中，沒有其他組合「更便宜而且蛋白質更多（至少一項嚴格較好）」者。
pareto_front <- function(price, protein) {
  ord <- order(price, -protein)
  best <- -Inf
  keep <- logical(length(price))
  for (i in ord) {
    if (protein[i] > best) { keep[i] <- TRUE; best <- protein[i] }
  }
  keep
}
cand <- which(!combos$excluded)
pf <- cand[pareto_front(combos$price[cand], combos$protein_g[cand])]
pareto <- combos[pf, c("store", "label", "price", "protein_g", "kcal", "protein_per_100")]
pareto <- pareto[order(pareto$price), ]
write_csv_utf8(pareto, file.path(out, "pareto.csv"))

# ----------------------------------------------------------------- 預算曲線
budgets <- seq(60, 400, by = 10)
curve <- do.call(rbind, lapply(unique(combos$store), function(s) {
  ok <- combos$store == s & !combos$excluded
  data.frame(store = s, budget = budgets,
             feasible = sapply(budgets, function(b) sum(ok & combos$price <= b)),
             max_protein = sapply(budgets, function(b) {
               x <- combos$protein_g[ok & combos$price <= b]
               if (length(x) == 0) NA else max(x)
             }))
}))
write_csv_utf8(curve, file.path(out, "budget_curve.csv"))

# ----------------------------------------------------------------- 蒙地卡羅：資料誤差
# 假設（寫在 README，可修改）：
#   營養誤差（均勻分布 ±e）：官方/店家點餐頁/外送平台標示 ±10%、第三方整理 ±15%、食物代換表估算 ±25%
#   價格：外送價換成門市價時打 75%~100%；第三方整理 ±5%；店家點餐頁不變
nut_err <- ifelse(m$is_estimated, 0.25,   # 目前沒有估算值；之後加入估算品項時適用
           ifelse(m$nutrition_source_type == "第三方", 0.15, 0.10))
price_lo <- ifelse(m$price_type == "外送平台", 0.75, ifelse(m$price_type == "第三方整理", 0.95, 1))
price_hi <- ifelse(m$price_type == "外送平台", 1.00, ifelse(m$price_type == "第三方整理", 1.05, 1))

has_top <- length(top_idx) > 0
if (has_top) {
  set.seed(SEED)
  in_top   <- integer(nrow(combos))
  prot_sim <- matrix(NA_real_, nrow = length(top_idx), ncol = SIMS)
  ppd_sim  <- matrix(NA_real_, nrow = length(top_idx), ncol = SIMS)
  for (k in seq_len(SIMS)) {
    p_item <- m$protein_g * runif(nrow(m), 1 - nut_err, 1 + nut_err)
    c_item <- m$price     * runif(nrow(m), price_lo, price_hi)
    p_c <- sum_by_combo(p_item)
    c_c <- sum_by_combo(c_item)
    top_k <- rank_combos(c_c, p_c, c_c <= BUDGET & !combos$excluded, TOP_N)
    in_top[top_k] <- in_top[top_k] + 1L
    prot_sim[, k] <- p_c[top_idx]
    ppd_sim[, k]  <- p_c[top_idx] / c_c[top_idx] * 100
  }
  stab <- combos[in_top > 0, c("store", "label", "price", "protein_g", "protein_per_100")]
  stab$prob_in_top <- round(in_top[in_top > 0] / SIMS, 3)
  stab <- stab[order(-stab$prob_in_top), ]
  write_csv_utf8(stab, file.path(out, "rank_stability.csv"))

  top <- combos[top_idx, c("store", "label", "price", "kcal", "protein_g", "protein_per_100",
                           "has_estimate", "price_from_delivery")]
  top$rank <- seq_len(nrow(top))
  top$protein_sim_low  <- round(apply(prot_sim, 1, quantile, 0.025), 1)
  top$protein_sim_high <- round(apply(prot_sim, 1, quantile, 0.975), 1)
  top$ppd_sim_low  <- round(apply(ppd_sim, 1, quantile, 0.025), 1)
  top$ppd_sim_high <- round(apply(ppd_sim, 1, quantile, 0.975), 1)
  top$prob_in_top <- round(in_top[top_idx] / SIMS, 3)
  top$protein_per_100 <- round(top$protein_per_100, 1)
  top <- top[, c("rank", setdiff(names(top), "rank"))]
  write_csv_utf8(top, file.path(out, "top_combos.csv"))
} else {
  cat("預算內沒有符合條件的組合：請提高預算或放寬排除條件。\n")
  top <- data.frame(rank = integer(), store = character(), label = character(), price = numeric(),
                    protein_g = numeric(), protein_per_100 = numeric(), prob_in_top = numeric())
  write_csv_utf8(top, file.path(out, "top_combos.csv"))
  write_csv_utf8(data.frame(store = character(), label = character(), prob_in_top = numeric()),
            file.path(out, "rank_stability.csv"))
}

# ----------------------------------------------------------------- 圖表（ggplot2）
# 中文字型依作業系統選擇；想用其他字型可設定環境變數 MEAL_FONT
os_name <- Sys.info()[["sysname"]]
font <- Sys.getenv("MEAL_FONT", switch(os_name,
  Windows = "Microsoft JhengHei",   # 微軟正黑體
  Darwin  = "PingFang TC",          # 蘋方
  "WenQuanYi Zen Hei"))             # Linux：文泉驛正黑
dev_type <- if (os_name == "Darwin" && capabilities("aqua")) "quartz" else "cairo"

# 配色：每張圖只用一個強調色（藍），其他是灰階；文字一律用深灰，不用資料顏色
accent        <- "#257de0"
neutral       <- "#9c9c9c"
neutral_light <- "#d6d6d6"
ink           <- "#191919"
ink2          <- "#666666"

theme_meal <- theme_minimal(base_size = 11, base_family = font) +
  theme(plot.title          = element_text(face = "bold", size = 13, colour = ink),
        plot.subtitle       = element_text(size = 9, colour = ink2, margin = margin(b = 10)),
        plot.title.position = "plot",
        axis.title          = element_text(size = 9.5, colour = ink2),
        axis.text           = element_text(size = 9, colour = ink2),
        panel.grid.minor    = element_blank(),
        panel.grid.major    = element_line(colour = "#ebebeb", linewidth = 0.3),
        plot.margin         = margin(14, 18, 12, 14))

save_plot <- function(plot, file) {
  png(file.path(out, file), width = 1600, height = 1100, res = 200, type = dev_type, family = font)
  print(plot)
  invisible(dev.off())
}
combo_name <- function(d) sprintf("%s｜%s", d$store, d$label)
store_order <- unique(m$store)

if (length(cand) > 0) {
  # 圖 1：價格與蛋白質，Pareto 前緣 ------------------------------------------
  d <- combos[!combos$excluded, ]
  d$in_budget <- d$price <= BUDGET
  feas <- d[d$in_budget, ]
  # 標出兩個重點組合。它們一定在前緣上，而前緣點的左上方一定是空的
  # （那裡的組合會更便宜又蛋白質更多），所以編號放在點的左上方不會蓋住資料。
  marks <- feas[0, ]
  note <- NULL
  if (nrow(feas) > 0) {
    best_ppd  <- feas[which.max(feas$protein_per_100), ]
    best_prot <- feas[which.max(feas$protein_g), ]
    same <- best_ppd$label == best_prot$label && best_ppd$store == best_prot$store
    marks <- if (same) best_ppd else rbind(best_ppd, best_prot)
    marks$tag <- c("①", "②")[seq_len(nrow(marks))]
    what <- if (same) "每 100 元蛋白質最高、也是預算內蛋白質最多" else c("每 100 元蛋白質最高", "預算內蛋白質最多")
    note <- paste(sprintf("%s %s：%s（%g 元、%g g、每 100 元 %.1f g）", marks$tag, what,
                          combo_name(marks), marks$price, marks$protein_g, marks$protein_per_100),
                  collapse = "\n")
  }
  y_span <- diff(range(d$protein_g))
  p1 <- ggplot(d, aes(price, protein_g)) +
    geom_vline(xintercept = BUDGET, linetype = "22", colour = ink2, linewidth = 0.4) +
    annotate("text", x = BUDGET, y = Inf, label = sprintf("  預算 %g 元", BUDGET),
             hjust = 0, vjust = 1.6, size = 3, colour = ink2, family = font) +
    geom_point(aes(colour = in_budget), size = 1.7) +
    scale_colour_manual(values = c(`TRUE` = neutral, `FALSE` = neutral_light), guide = "none") +
    geom_step(data = pareto, colour = accent, linewidth = 0.7, direction = "hv") +
    geom_point(data = pareto, shape = 21, fill = accent, colour = "white", size = 2.6, stroke = 0.6) +
    labs(title = "價格與蛋白質：藍色階梯是 Pareto 前緣",
         subtitle = sprintf(paste0("每個點是一種同店組合（n = %d）。前緣上的組合，找不到更便宜又蛋白質更多的選擇；",
                                   "\n深灰色在預算內，淺灰色超出預算。"), nrow(d)),
         caption = note, x = "組合價格（元）", y = "蛋白質（g）") +
    theme_meal +
    theme(plot.caption = element_text(hjust = 0, size = 9, colour = ink, lineheight = 1.3,
                                      margin = margin(t = 10)),
          plot.caption.position = "plot")
  if (nrow(marks) > 0) {
    p1 <- p1 + geom_text(data = marks, aes(label = tag), nudge_x = -2, nudge_y = y_span * 0.035,
                         hjust = 1, vjust = 0, size = 4, colour = ink, family = font)
  }
  save_plot(p1, "pareto.png")

  # 圖 2：預算曲線，每家店一格（small multiples，共用 y 軸方便比較） ----------
  cv <- curve[!is.na(curve$max_protein), ]
  if (nrow(cv) > 0) {
    cv$store <- factor(cv$store, levels = store_order)
    at_budget <- do.call(rbind, lapply(split(cv, cv$store, drop = TRUE), function(x) {
      x <- x[x$budget <= BUDGET, ]
      if (nrow(x) == 0) NULL else x[which.max(x$budget), ]
    }))
    p2 <- ggplot(cv, aes(budget, max_protein)) +
      geom_vline(xintercept = BUDGET, linetype = "22", colour = ink2, linewidth = 0.35) +
      geom_step(colour = accent, linewidth = 0.7) +
      facet_wrap(~ store, nrow = 2) +
      labs(title = "預算增加時，各店可達到的最高蛋白質",
           subtitle = sprintf("每格一家店，y 軸刻度相同。虛線是預算 %g 元，數字是該預算下最多可得的蛋白質。", BUDGET),
           x = "預算（元）", y = "最高蛋白質（g）") +
      theme_meal +
      theme(strip.text = element_text(face = "bold", colour = ink, hjust = 0, size = 10),
            panel.spacing = unit(14, "pt"))
    none <- setdiff(levels(cv$store), as.character(at_budget$store))
    if (length(none) > 0) {
      p2 <- p2 + geom_text(data = data.frame(store = factor(none, levels = levels(cv$store))),
                           aes(x = BUDGET, y = -Inf, label = sprintf(" %g 元內沒有組合", BUDGET)),
                           inherit.aes = FALSE, hjust = 0, vjust = -0.8, size = 2.8,
                           colour = ink2, family = font)
    }
    if (!is.null(at_budget) && nrow(at_budget) > 0) {
      p2 <- p2 +
        geom_point(data = at_budget, colour = accent, size = 2.2) +
        geom_text(data = at_budget, aes(label = sprintf("%g g", max_protein)),
                  hjust = 1.15, vjust = -0.7, size = 2.9, colour = ink, family = font)
    }
    save_plot(p2, "budget_curve.png")
  }
}

if (has_top) {
  # 圖 3：前 N 名與模擬區間 ----------------------------------------------------
  t3 <- top
  if (RANK_BY == "protein") {
    t3$value <- t3$protein_g;       t3$lo <- t3$protein_sim_low; t3$hi <- t3$protein_sim_high
    x_title <- "蛋白質（g）"
  } else {
    t3$value <- t3$protein_per_100; t3$lo <- t3$ppd_sim_low;     t3$hi <- t3$ppd_sim_high
    x_title <- "每 100 元可得蛋白質（g）"
  }
  t3$name <- sprintf("%d. %s（%g 元）", t3$rank, combo_name(t3), t3$price)
  t3$name <- factor(t3$name, levels = rev(t3$name))
  p3 <- ggplot(t3, aes(value, name)) +
    geom_linerange(aes(xmin = lo, xmax = hi), colour = accent, linewidth = 0.7) +
    geom_point(colour = accent, size = 2.4) +
    geom_text(aes(x = hi, label = sprintf("%.0f%%", prob_in_top * 100)),
              hjust = -0.35, size = 2.9, colour = ink2, family = font) +
    scale_x_continuous(expand = expansion(mult = c(0.05, 0.14))) +
    labs(title = sprintf("預算 %g 元內，%s最高的 %d 個組合", BUDGET,
                         if (RANK_BY == "protein") "蛋白質" else "每 100 元蛋白質", nrow(t3)),
         subtitle = sprintf(paste0("點是資料表的數值；橫線是資料誤差模擬（%d 次）的 95%% 區間；",
                                   "\n右側百分比是模擬中仍留在前 %d 名的比例。"), SIMS, TOP_N),
         x = x_title, y = NULL) +
    theme_meal +
    theme(panel.grid.major.y = element_blank(),
          axis.text.y = element_text(size = 8.5, colour = ink))
  save_plot(p3, "top_combos.png")
}

# ----------------------------------------------------------------- 摘要
if (has_top) cat(sprintf("\n預算內%s最高的組合：\n", if (RANK_BY == "protein") "蛋白質" else "每 100 元蛋白質"))
if (has_top) print(top[, c("rank", "store", "label", "price", "protein_g", "protein_per_100", "prob_in_top")],
                   row.names = FALSE)
cat("\n提醒：部分數值來自第三方整理，結果只是選擇輔助，不代表健康或醫療效果。\n")
