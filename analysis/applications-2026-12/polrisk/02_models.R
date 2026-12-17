.libPaths(c("RLIB", .libPaths()))
suppressMessages({library(survival); library(ape); library(phylolm)})
d <- read.delim("table.tsv", stringsAsFactors = FALSE, na.strings = c("NA", ""))
tree <- read.tree("REPO/local-corpora/trait-vision/applications/phylo/v0.1/ALLMB.tre")
# generalisation given effort: residual of the number of visitor groups / visitor taxa on effort
d$gen_groups <- as.numeric(scale(resid(lm(ngroups ~ log_records + log_studies, d))))
d$gen_taxa <- as.numeric(scale(resid(lm(log_taxa ~ log_records + log_studies, d))))
d$woody <- d$C_woody
out <- list()
run <- function(dd, y, x, ctl, tag) {
  dd$y <- dd[[y]]; dd$x <- dd[[x]]
  dd <- dd[complete.cases(dd[, c("y", "x", ctl)]), ]
  if (sum(dd$y) < 20) return()
  f <- as.formula(paste("y ~ x +", paste(ctl, collapse = "+")))
  add <- function(model, b, se, n, k) out[[length(out) + 1]] <<- data.frame(set = tag, outcome = y, predictor = x, model = model, n = n, events = k,
      OR = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se), p = 2 * pnorm(-abs(b / se)))
  m <- glm(f, binomial, dd); s <- summary(m)$coefficients["x", ]; add("glm", s[1], s[2], nrow(dd), sum(dd$y))
  for (st in c("family", "genus")) {
    dd$st <- dd[[st]]; cnt <- tapply(dd$y, dd$st, function(z) length(unique(z))); k <- dd[dd$st %in% names(cnt)[cnt == 2], ]
    m <- tryCatch(clogit(update(f, . ~ . + strata(st)), k), error = function(e) NULL)
    if (!is.null(m)) { s <- summary(m)$coefficients["x", ]; add(paste("within", st), s[1], s[3], nrow(k), sum(k$y)) }
  }
  p <- dd[!is.na(dd$tip) & !duplicated(dd$tip) & dd$tip %in% tree$tip.label, ]
  if (nrow(p) > 8000) { set.seed(1); p <- p[sample(nrow(p), 8000), ] }
  rownames(p) <- p$tip; tr <- keep.tip(tree, p$tip)
  m <- tryCatch(phyloglm(f, p, tr, method = "logistic_MPLE", btol = 30), error = function(e) NULL)
  if (!is.null(m)) { s <- summary(m)$coefficients["x", ]; add("phyloglm", s[1], s[2], nrow(p), sum(p$y)) }
}
eff <- c("log_studies", "log_records")
for (tag in c("all", "min3studies")) {
  dd <- if (tag == "all") d else d[d$n_studies >= 3, ]
  for (x in c("vert", "bee_only", "gen_groups", "gen_taxa")) {
    run(dd, "threatened", x, c(eff, "log_countries", "abslat", "island_only"), tag)
    run(dd, "naturalised", x, c(eff, "log_native", "abslat"), tag)
    run(dd, "glonaf", x, c(eff, "log_native", "abslat"), tag)
  }
}
# with growth form, where known
for (x in c("vert", "gen_groups", "gen_taxa")) { run(d, "threatened", x, c(eff, "log_countries", "abslat", "island_only", "woody"), "with woody"); run(d, "naturalised", x, c(eff, "log_native", "abslat", "woody"), "with woody") }
# effort itself, as the size of the confound
run(d, "threatened", "log_studies", c("log_records", "log_countries", "abslat", "island_only"), "effort"); run(d, "naturalised", "log_studies", c("log_records", "log_native", "abslat"), "effort")
r <- do.call(rbind, out); write.table(r, "results.tsv", sep = "\t", quote = FALSE, row.names = FALSE)
r[, 7:10] <- signif(r[, 7:10], 3); print(r, row.names = FALSE)
