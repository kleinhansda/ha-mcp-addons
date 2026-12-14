
## Ergänzt von der App Open Terminal (ha-addons)
## CRAN ohne Rückfrage (das Modell arbeitet nicht interaktiv), Pakete parallel bauen.
local({
  options(repos = c(CRAN = "https://cloud.r-project.org"))
  options(Ncpus = max(1L, parallel::detectCores(logical = FALSE), na.rm = TRUE))
})
## TinyTeX im Home vor das System-LaTeX (wie /etc/profile.d/zz-tinytex.sh), auch für Rscript ohne Shell:
## rmarkdown::render() nimmt sonst das minimale LaTeX des Images (ohne lmodern).
local({
  tt <- Sys.glob(file.path(Sys.getenv("HOME"), ".TinyTeX", "bin", "*-linux"))
  tt <- tt[file.exists(file.path(tt, "lualatex")) | file.exists(file.path(tt, "pdflatex"))]
  if (length(tt) > 0 && !(tt[1] %in% strsplit(Sys.getenv("PATH"), ":", fixed = TRUE)[[1]]))
    Sys.setenv(PATH = paste(tt[1], Sys.getenv("PATH"), sep = ":"))
})
