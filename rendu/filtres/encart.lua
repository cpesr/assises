traverse = "topdown"

local box_types = {
  {class = "encart", label = "Encart"},
  {class = "recommandation", label = "Recommandation"},
  {class = "recommandation-subsidiaire", label = "Recommandation subsidiaire"},
  {class = "proposition", label = "Proposition"},
  {class = "proposition-subsidiaire", label = "Proposition subsidiaire"},
  {class = "amendement", label = "Amendement"},
  {class = "chantier-prospectif", label = "Chantier prospectif"},
}
local counters = {}

function Header(header)
  if header.level == 1 then
    counters = {}
  end
end

function Div(div)
  if FORMAT ~= "latex" then
    return nil
  end

  local box_type
  for _, candidate in ipairs(box_types) do
    if div.classes:includes(candidate.class) then
      box_type = candidate
      break
    end
  end
  if not box_type then
    return nil
  end

  local class = box_type.class
  counters[class] = (counters[class] or 0) + 1
  local display_title = box_type.label .. " " .. counters[class]
  local title = div.attributes.title
  if title and title ~= "" then
    display_title = display_title .. " : " .. title
  end
  local title_doc = pandoc.Pandoc({pandoc.Plain({pandoc.Str(display_title)})})
  local latex_title = pandoc.write(title_doc, "latex"):gsub("\n$", "")
  local options = "assises " .. class .. ",title={" .. latex_title .. "}"

  div.content:insert(1, pandoc.RawBlock("latex", "\\begin{tcolorbox}[" .. options .. "]"))
  div.content:insert(pandoc.RawBlock("latex", "\\end{tcolorbox}"))
  -- Garder un Div pour que le parcours traite aussi les encarts imbriqués.
  return pandoc.Div(div.content)
end
