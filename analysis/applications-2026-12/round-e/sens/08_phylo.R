# Question 4, step 2: Pagel's lambda of the species slopes with known sampling variance (maximum likelihood), and with the sampling variance ignored.
# V = sigma2 * (lambda * C_offdiag + diag(C)) + diag(se^2);  Rscript 08_phylo.R
.libPaths(c("~/tmp/flopo-trait-vision/Rlib", .libPaths())); suppressMessages(library(ape))
d0 <- read.delim("results/species_slopes.tsv", quote = "", stringsAsFactors = FALSE); res <- list()
tree <- read.tree("/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/phylo/v0.1/ALLMB.tre")
fitlam <- function(y, se, C, X, use_se = TRUE) {
  n <- length(y); dC <- diag(C); h <- max(dC)
  nll <- function(lam, ret = FALSE) {
    prof <- function(ls2) { V <- exp(ls2) * (lam * C + (1 - lam) * diag(dC)) / h + diag(if (use_se) se^2 else rep(0, n)); U <- chol(V); Vi <- chol2inv(U)
      b <- solve(t(X) %*% Vi %*% X, t(X) %*% Vi %*% y); r <- y - X %*% b; v <- sum(log(diag(U))) + 0.5 * sum(r * (Vi %*% r)); attr(v, "b") <- b; attr(v, "bv") <- solve(t(X) %*% Vi %*% X); v }
    o <- optimize(prof, c(-8, 6)); if (ret) return(list(nll = o$objective, s2 = exp(o$minimum), f = prof(o$minimum))); o$objective }
  grid <- seq(0, 1, 0.05); v <- sapply(grid, nll); best <- optimize(nll, c(max(0, grid[which.min(v)] - 0.05), min(1, grid[which.min(v)] + 0.05))); lam <- best$minimum; m <- min(best$objective, v)
  inside <- grid[v - m <= 1.92]; f <- nll(lam, TRUE)
  list(lambda = lam, lo = min(inside), hi = max(inside), lrt0 = 2 * (v[1] - m), sigma = sqrt(f$s2), mean = attr(f$f, "b")[1], coef = attr(f$f, "b"), coefse = sqrt(diag(attr(f$f, "bv"))))
}
cfg <- list(c("main", 2, "all"), c("main", 5, "all"), c("main", 2, "north"), c("equal", 2, "all"), c("effort", 2, "all"))
for (cf in cfg) { ctl <- cf[1]; maxse <- as.numeric(cf[2]); reg <- cf[3]
  d <- d0[d0$control == ctl & !is.na(d0$tip) & d0$se < maxse & !duplicated(paste(d0$control, d0$tip)), ]; if (reg == "north") d <- d[d$south < 0.5, ]
  d <- d[d$tip %in% tree$tip.label, ]; if (nrow(d) > 1500) { set.seed(1); d <- d[sample(nrow(d), 1500), ] }   # random 1,500 species keep the dense likelihood fast
  tr <- keep.tip(tree, d$tip); C <- vcv(tr); d <- d[match(rownames(C), d$tip), ]; X <- cbind(rep(1, nrow(d)))
  a <- fitlam(d$slope, d$se, C, X, TRUE); b <- fitlam(d$slope, d$se, C, X, FALSE)
  X2 <- cbind(1, scale(d$cday)[, 1], scale(d$Tpre)[, 1]); a2 <- fitlam(d$slope, d$se, C, X2, TRUE)
  res[[length(res) + 1]] <- data.frame(control = ctl, max_se = maxse, region = reg, species = nrow(d), lambda_me = a$lambda, lo = a$lo, hi = a$hi, lrt_vs_0 = a$lrt0, sd_phylo = a$sigma, mean = a$mean,
    lambda_no_me = b$lambda, lo_no_me = b$lo, hi_no_me = b$hi, lambda_me_given_date_and_temperature = a2$lambda, coef_date_per_sd = a2$coef[2], se_date = a2$coefse[2], coef_Tpre_per_sd = a2$coef[3], se_Tpre = a2$coefse[3])
  print(res[[length(res)]]); write.table(do.call(rbind, res), "results/phylo.tsv", sep = "\t", quote = FALSE, row.names = FALSE)
}
