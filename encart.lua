function Div(div)
  if FORMAT ~= "latex" or not div.classes:includes("encart") then
    return nil
  end

  local options = "assises encart"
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
