# Quick version of 08_phylo.R: main species slopes with standard error under 2, Pagel's lambda with known sampling variance, coarse grid. -> results/phylo_quick.tsv
.libPaths(c("~/tmp/flopo-trait-vision/Rlib", .libPaths())); suppressMessages(library(ape))
d <- read.delim("results/species_slopes.tsv", quote = "", stringsAsFactors = FALSE); d <- d[d$control == "main" & !is.na(d$tip) & d$se < 2 & !duplicated(d$tip), ]
tree <- read.tree("/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/phylo/v0.1/ALLMB.tre"); d <- d[d$tip %in% tree$tip.label, ]
tr <- keep.tip(tree, d$tip); C <- vcv(tr); d <- d[match(rownames(C), d$tip), ]; n <- nrow(d); dC <- diag(C); h <- max(dC); y <- d$slope; X <- matrix(1, n, 1); cat("species", n, "\n")
nll <- function(lam, use_se) { prof <- function(ls2) { V <- exp(ls2) * (lam * C + (1 - lam) * diag(dC)) / h + diag(if (use_se) d$se^2 else rep(0, n)); U <- chol(V); Vi <- chol2inv(U)
    b <- sum(Vi %*% y) / sum(Vi); r <- y - b; sum(log(diag(U))) + 0.5 * sum(r * (Vi %*% r)) }; o <- optimize(prof, c(-8, 6), tol = 0.01); c(o$objective, exp(o$minimum)) }
grid <- seq(0, 1, 0.1); out <- list()
for (use_se in c(TRUE, FALSE)) { v <- t(sapply(grid, nll, use_se = use_se)); m <- min(v[, 1]); ins <- grid[v[, 1] - m <= 1.92]
  out[[length(out) + 1]] <- data.frame(sampling_variance = use_se, species = n, lambda = grid[which.min(v[, 1])], lo = min(ins), hi = max(ins), lrt_vs_0 = 2 * (v[1, 1] - m), sd_at_best = sqrt(v[which.min(v[, 1]), 2]), profile = paste(round(v[, 1] - m, 2), collapse = " "))
  print(out[[length(out)]]); write.table(do.call(rbind, out), "results/phylo_quick.tsv", sep = "\t", quote = FALSE, row.names = FALSE) }
