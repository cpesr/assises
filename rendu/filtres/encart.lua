function Div(div)
  if FORMAT ~= "latex" then
    return nil
  end

  local options
  for _, class in ipairs({"encart", "recommandation", "proposition"}) do
    if div.classes:includes(class) then
      options = "assises " .. class
      break
    end
  end
  if not options then
    return nil
  end

  local title = div.attributes.title
  if title and title ~= "" then
    local title_doc = pandoc.Pandoc({pandoc.Plain({pandoc.Str(title)})})
    local latex_title = pandoc.write(title_doc, "latex"):gsub("\n$", "")
    options = options .. ",title={" .. latex_title .. "}"
  end

  div.content:insert(1, pandoc.RawBlock("latex", "\\begin{tcolorbox}[" .. options .. "]"))
  div.content:insert(pandoc.RawBlock("latex", "\\end{tcolorbox}"))
  return div.content
end
