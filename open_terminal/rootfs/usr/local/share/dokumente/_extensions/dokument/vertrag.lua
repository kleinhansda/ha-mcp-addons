-- Quarto-Filter für Verträge in Word und HTML (Erweiterung „dokument“, art: vertrag).
-- Setzt die Vertragsparteien (parteien) vor den Text und die Unterschriften (unterschriften) als
-- Tabelle mit zwei Spalten ans Ende: Ort und Datum, Unterschrift (Bild oder Linie), Rolle und Name.
-- Das PDF gestaltet beides in typst-template.typ.

local function s(v)
  if v == nil then return nil end
  local t = pandoc.utils.stringify(v)
  if t == "" then return nil end
  return t
end

local LINIE = "______________________________"

local function zelle(u)
  local bl = {}
  local od = {}
  for _, k in ipairs({ "ort", "datum" }) do if s(u[k]) then table.insert(od, s(u[k])) end end
  table.insert(bl, pandoc.Para({ pandoc.Str(#od > 0 and table.concat(od, ", ") or LINIE) }))
  table.insert(bl, pandoc.Para({ pandoc.Emph({ pandoc.Str("Ort, Datum") }) }))
  if s(u.bild) then
    table.insert(bl, pandoc.Para({ pandoc.Image({}, s(u.bild), "", { width = "45mm" }) }))
  else
    table.insert(bl, pandoc.Para({ pandoc.LineBreak(), pandoc.LineBreak() }))
  end
  table.insert(bl, pandoc.Para({ pandoc.Str(LINIE) }))
  local unten = {}
  if s(u.rolle) then table.insert(unten, pandoc.Emph({ pandoc.Str(s(u.rolle)) })) end
  if s(u.rolle) and s(u.name) then table.insert(unten, pandoc.LineBreak()) end
  if s(u.name) then table.insert(unten, pandoc.Str(s(u.name))) end
  if #unten > 0 then table.insert(bl, pandoc.Para(unten)) end
  return bl
end

function Pandoc(doc)
  local m = doc.meta
  if not (m.art and pandoc.utils.stringify(m.art) == "vertrag") then return nil end
  if not (quarto.doc.is_format("docx") or quarto.doc.is_format("html")) then return nil end
  local vorne, hinten = {}, {}

  for _, p in ipairs(m.parteien or {}) do
    local inl = {}
    if s(p.rolle) then table.insert(inl, pandoc.Strong({ pandoc.Str(s(p.rolle) .. ":") })); table.insert(inl, pandoc.Space()) end
    local rest = {}
    for _, k in ipairs({ "name", "anschrift" }) do if s(p[k]) then table.insert(rest, s(p[k])) end end
    table.insert(inl, pandoc.Str(table.concat(rest, ", ")))
    table.insert(vorne, pandoc.Para(inl))
  end

  local liste = m.unterschriften or {}
  if #liste > 0 then
    local zeilen = {}
    for i = 1, #liste, 2 do
      local links = { pandoc.Plain({}) }
      local rechts = { pandoc.Plain({}) }
      links = zelle(liste[i])
      if liste[i + 1] then rechts = zelle(liste[i + 1]) end
      table.insert(zeilen, { links, rechts })
    end
    local tab = pandoc.SimpleTable({}, { pandoc.AlignLeft, pandoc.AlignLeft }, { 0.5, 0.5 }, {}, zeilen)
    table.insert(hinten, pandoc.Div({ pandoc.utils.from_simple_table(tab) }, { class = "unterschriften" }))
  end

  local bl = {}
  for _, b in ipairs(vorne) do table.insert(bl, b) end
  for _, b in ipairs(doc.blocks) do table.insert(bl, b) end
  for _, b in ipairs(hinten) do table.insert(bl, b) end
  return pandoc.Pandoc(bl, m)
end
