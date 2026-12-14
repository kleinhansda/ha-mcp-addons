# TinyTeX im Home (z. B. von tinytex::install_tinytex()) vor das System-LaTeX. Das LaTeX des Images ist
# minimal (texlive-latex-base, ohne lmodern und viele Pakete); TinyTeX lädt fehlende Pakete selbst nach.
for _t in "$HOME"/.TinyTeX/bin/*-linux; do
  { [ -x "$_t/lualatex" ] || [ -x "$_t/pdflatex" ]; } || continue
  case ":$PATH:" in *":$_t:"*) ;; *) PATH="$_t:$PATH"; export PATH ;; esac
  break
done
unset _t
