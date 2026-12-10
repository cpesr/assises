function Pandoc(doc)
  if FORMAT ~= "latex" then
    return
  end

  local header = doc.meta["cover-header"]
  if header then
    local text = pandoc.utils.stringify(header)
    local latex = pandoc.write(pandoc.Pandoc({
      pandoc.Plain({pandoc.Str(text)})
    }), "latex"):gsub("\n$", "")
    doc.blocks:insert(1, pandoc.RawBlock("latex", "\\newcommand{\\coverheadertext}{" .. latex .. "}"))
  end

  local cover = pandoc.path.join({
    pandoc.path.directory(PANDOC_SCRIPT_FILE), "..", "latex", "gtplf-frontpage-bis.tex"
  })
  doc.blocks:insert(header and 2 or 1, pandoc.RawBlock("latex", "\\input{" .. cover .. "}"))
  if doc.meta["cover-participants"] == false then
    doc.blocks:insert(1, pandoc.RawBlock("latex", "\\def\\coveromitparticipants{}"))
  end
  return doc
end
