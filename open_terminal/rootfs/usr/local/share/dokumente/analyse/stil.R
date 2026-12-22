# Hausstil für Analyse-Berichte (dokument, Art analyse). dokument lädt die Datei vor dem ersten
# R-Block; vorher setzt es dokument_stil ("persoenlich" oder "hannesbraeu"). Von Hand:
#   dokument_stil <- "persoenlich"; source("/usr/local/share/dokumente/analyse/stil.R")
# Stellt bereit: theme_dokument(), dokument_farben, tabelle(), zahl(), prozent(), sitzungsinfo().

if (!exists("dokument_stil")) dokument_stil <- "persoenlich"

.dokument_stile <- list(
  persoenlich = list(
    schrift = "IBM Plex Sans", text = "#161616", leise = "#525252", linie = "#c6c6c6",
    akzent = "#0f62fe",
    # IBM Carbon, kategoriale Palette (Reihenfolge für gute Unterscheidbarkeit)
    farben = c("#0f62fe", "#9f1853", "#198038", "#8a3800", "#6929c4", "#005d5d", "#b28600", "#fa4d56")
  ),
  hannesbraeu = list(
    schrift = "Nunito Sans", text = "#333333", leise = "#555555", linie = "#cccccc",
    akzent = "#000000",
    farben = c("#000000", "#7a7a7a", "#b5b5b5", "#3d3d3d", "#9c9c9c", "#d4d4d4")
  )
)
.ds <- .dokument_stile[[dokument_stil]]
if (is.null(.ds)) .ds <- .dokument_stile$persoenlich
dokument_farben <- .ds$farben

# Deutsche Zahlen in Text und Tabellen: 1.234,5
options(OutDec = ",", knitr.kable.NA = "–", scipen = 6, digits = 4)

zahl <- function(x, stellen = 1, ...) {
  formatC(x, format = "f", digits = stellen, big.mark = ".", decimal.mark = ",", ...)
}
prozent <- function(x, stellen = 0) paste0(zahl(100 * x, stellen), " %")

if (requireNamespace("ggplot2", quietly = TRUE)) {
  theme_dokument <- function(grundgroesse = 10) {
    ggplot2::theme_minimal(base_size = grundgroesse, base_family = .ds$schrift) +
      ggplot2::theme(
        text = ggplot2::element_text(colour = .ds$text),
        plot.title = ggplot2::element_text(face = "bold", size = ggplot2::rel(1.1), hjust = 0,
                                           margin = ggplot2::margin(b = 4)),
        plot.title.position = "plot",
        plot.subtitle = ggplot2::element_text(colour = .ds$leise, hjust = 0, margin = ggplot2::margin(b = 8)),
        plot.caption = ggplot2::element_text(colour = .ds$leise, size = ggplot2::rel(0.8), hjust = 0),
        plot.caption.position = "plot",
        axis.title = ggplot2::element_text(colour = .ds$leise, size = ggplot2::rel(0.9)),
        axis.text = ggplot2::element_text(colour = .ds$leise),
        axis.line.x = ggplot2::element_line(colour = .ds$text, linewidth = 0.3),
        panel.grid.major = ggplot2::element_line(colour = .ds$linie, linewidth = 0.25),
        panel.grid.minor = ggplot2::element_blank(),
        panel.grid.major.x = ggplot2::element_blank(),
        legend.position = "top", legend.justification = "left",
        legend.title = ggplot2::element_text(colour = .ds$leise, size = ggplot2::rel(0.9)),
        strip.text = ggplot2::element_text(face = "bold", hjust = 0),
        plot.background = ggplot2::element_rect(fill = "white", colour = NA),
        plot.margin = ggplot2::margin(6, 8, 6, 6)
      )
  }
  ggplot2::theme_set(theme_dokument())
  options(ggplot2.discrete.colour = dokument_farben, ggplot2.discrete.fill = dokument_farben)
  .geom <- function(g, werte) tryCatch(ggplot2::update_geom_defaults(g, werte), error = function(e) NULL)
  for (g in c("point", "line", "path", "smooth", "step")) .geom(g, list(colour = .ds$akzent))
  for (g in c("bar", "col", "area", "density")) .geom(g, list(fill = .ds$akzent, colour = NA))
  .geom("boxplot", list(colour = .ds$text, fill = "white"))
  .geom("violin", list(colour = .ds$text, fill = .ds$linie))
  .geom("text", list(family = .ds$schrift, colour = .ds$text))
  rm(g)
}

# Tabelle im Hausstil: Zahlen deutsch formatiert, Zahlenspalten rechtsbündig. Beschriftung und
# Querverweis kommen aus den Block-Optionen (#| label: tbl-… und #| tbl-cap: …).
tabelle <- function(x, stellen = 1, spalten = NULL, ...) {
  x <- as.data.frame(x, check.names = FALSE)
  if (!is.null(spalten)) names(x) <- spalten
  zahlen <- vapply(x, is.numeric, logical(1))
  for (i in which(zahlen)) {
    ganz <- all(is.na(x[[i]]) | x[[i]] == round(x[[i]]))
    x[[i]] <- ifelse(is.na(x[[i]]), NA, zahl(x[[i]], if (ganz) 0 else stellen))
  }
  knitr::kable(x, align = ifelse(zahlen, "r", "l"), row.names = FALSE, ...)
}

# Anhang „Reproduzierbarkeit“: R-Version, Plattform und die geladenen Pakete (library()) mit Version;
# alle = TRUE listet auch die indirekt geladenen.
sitzungsinfo <- function(alle = FALSE) {
  basis <- c("base", "stats", "graphics", "grDevices", "utils", "datasets", "methods", "compiler", "tools", "grid")
  pakete <- if (alle) loadedNamespaces() else .packages()
  pakete <- sort(setdiff(pakete, basis))
  info <- data.frame(
    Paket = c("R", pakete),
    Version = c(paste(R.version$major, R.version$minor, sep = "."),
                vapply(pakete, function(p) as.character(utils::packageVersion(p)), character(1))),
    check.names = FALSE
  )
  if (!alle) {
    weitere <- length(setdiff(loadedNamespaces(), c(basis, pakete)))
    if (weitere > 0) info <- rbind(info, data.frame(Paket = "weitere (indirekt geladen)", Version = as.character(weitere)))
  }
  knitr::kable(info, row.names = FALSE, align = c("l", "l"))
}
