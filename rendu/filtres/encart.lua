local box_types = {
  {class = "encart", label = "Encart"},
  {class = "recommandation", label = "Recommandation"},
  {class = "recommandation-subsidiaire", label = "Recommandation subsidiaire"},
  {class = "proposition", label = "Proposition"},
  {class = "proposition-subsidiaire", label = "Proposition subsidiaire"},
  {class = "amendement", label = "Amendement"},
  {class = "recommandation-amendement", label = "Recommandation"},
  {class = "chantier-prospectif", label = "Chantier prospectif"},
}
local function begin_box(options)
  return pandoc.RawBlock("latex", "\\begin{tcolorbox}[" .. options .. "]")
end

local function end_box()
  return pandoc.RawBlock("latex", "\\end{tcolorbox}")
end

local function latex_text(value)
  local doc = pandoc.Pandoc({pandoc.Plain({pandoc.Str(value)})})
  return pandoc.write(doc, "latex"):gsub("\n$", "")
end

local function latex_title(box_type, number, title, chapter_label)
  local prefix = chapter_label and ("\\ref*{" .. chapter_label .. "}.") or ""
  local display_title = box_type.label .. " " .. prefix .. number
  if title and title ~= "" then
    display_title = display_title .. " : " .. latex_text(title)
  end
  return display_title
end

local entry_attribute = "assises-encadre-index"

local function linked_title(entry)
  return "\\hyperlink{" .. entry.anchor .. "}{\\textcolor{white}{" .. entry.title .. "}}"
end

local function render_box(content, entry, title, anchor)
  local options = "assises " .. entry.class .. ",title={" .. title .. "}"
  if anchor then
    options = options .. ",phantom={\\hypertarget{" .. anchor .. "}{}}"
  end
  local blocks = pandoc.Blocks({begin_box(options)})
  blocks:extend(content)
  blocks:insert(end_box())
  return pandoc.Div(blocks)
end

local function clear_identifier(element)
  element.identifier = ""
  return element
end

local function copy_content(content, entries)
  return pandoc.Div(content):walk({
    Header = function(header)
      return pandoc.Para({pandoc.Strong(header.content)})
    end,
    Span = clear_identifier,
    Code = clear_identifier,
    CodeBlock = clear_identifier,
    Link = clear_identifier,
    Image = clear_identifier,
    Table = clear_identifier,
    Figure = clear_identifier,
    Div = function(div)
      if div.classes:includes("recap") then
        return {}
      end
      local entry = entries[tonumber(div.attributes[entry_attribute])]
      if entry then
        return render_box(div.content, entry, linked_title(entry))
      end
      return clear_identifier(div)
    end,
  }).content
end

function Pandoc(doc)
  if FORMAT ~= "latex" then
    return nil
  end

  local counters = {}
  local entries = {}
  local writer_options = PANDOC_WRITER_OPTIONS
  local chapter_level = writer_options.top_level_division == "top-level-part" and 2 or 1
  local chapter_index = 0
  local chapter_label
  doc = doc:walk({
    traverse = "topdown",
    Header = function(header)
      if header.level > chapter_level then
        return nil
      end
      counters = {}
      chapter_label = nil
      if header.level == chapter_level and writer_options.number_sections
          and not header.classes:includes("unnumbered") then
        chapter_index = chapter_index + 1
        chapter_label = "assises-encadres-chapitre-" .. chapter_index
        return {header, pandoc.RawBlock("latex", "\\label{" .. chapter_label .. "}")}, false
      end
    end,
    Div = function(div)
      if div.classes:includes("recap") then
        return nil, false
      end
      for _, box_type in ipairs(box_types) do
        local class = box_type.class
        if div.classes:includes(class) then
          counters[class] = (counters[class] or 0) + 1
          local entry = {
            class = class,
            title = latex_title(box_type, counters[class], div.attributes.title, chapter_label),
            anchor = "assises-encadre-" .. (#entries + 1),
          }
          entries[#entries + 1] = entry
          div.attributes[entry_attribute] = tostring(#entries)
          return div
        end
      end
    end,
  })

  -- Les contenus incluent maintenant les indices des encadrés imbriqués.
  doc:walk({
    Div = function(div)
      local entry = entries[tonumber(div.attributes[entry_attribute])]
      if entry then
        entry.content = div.content
      end
    end,
  })

  return doc:walk({
    traverse = "topdown",
    Div = function(div)
      if div.classes:includes("callout") then
        return render_box(div.content, {class = "callout"}, "Avertissement")
      end
      local original = entries[tonumber(div.attributes[entry_attribute])]
      if original then
        return render_box(div.content, original, original.title, original.anchor)
      end
      if not div.classes:includes("recap") then
        return nil
      end
      local types = div.attributes.types
      local selected = {}
      for class in (types or ""):gmatch("[^,%s]+") do
        selected[class] = true
      end
      local blocks = pandoc.Blocks({})
      for _, entry in ipairs(entries) do
        if not types or selected[entry.class] then
          if div.attributes.contenu == "oui" then
            blocks:insert(render_box(copy_content(entry.content, entries), entry, linked_title(entry)))
          else
            blocks:insert(begin_box("assises " .. entry.class .. ",assises recap"))
            blocks:insert(pandoc.RawBlock("latex", "\\noindent" .. linked_title(entry)))
            blocks:insert(end_box())
          end
        end
      end
      return blocks, false
    end
  })
end
