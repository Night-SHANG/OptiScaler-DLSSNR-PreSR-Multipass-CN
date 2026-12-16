"""Pre-SR 0.10's custom ImGui helpers. Only touch text on the display side.

In particular, tab labels are used as navigation keys, box IDs are saved, and
the third member of an OverlayPreset is an encoded settings string. None of
those tables may be rewritten in place.
"""
import re

from loclib import Candidate, _string_literals_in_region, find_matching, mask_cpp, should_exclude

MENU = 'OptiScaler/menu/menu_common.cpp'
NR = 'OptiScaler/dlssnr/'


def presr_candidates(text, rel, rules):
    if rel not in (MENU, NR + 'DlssNr_Menu.cpp', NR + 'NrNvfp4.h',
                   'OptiScaler/low_latency/input/input_common.cpp'):
        return []
    masked = mask_cpp(text)
    found = []

    def add(lit, context, rewrite=True):
        a, b, src, expr = lit
        if not should_exclude(src, rules):
            found.append(Candidate(rel, context, 0, src, a, b, text.count('\n', 0, a) + 1, expr, rewrite))

    def table(anchor, cols):
        for m in re.finditer(anchor + r'\s*=\s*\{', masked):
            begin = m.end()
            end = find_matching(text, begin - 1, '{', '}')
            if end < 0:
                raise ValueError('unclosed UI table in ' + rel)
            while begin < end:
                row = masked.find('{', begin, end)
                if row < 0:
                    break
                close = find_matching(text, row, '{', '}')
                if close < 0:
                    raise ValueError('unclosed UI row in ' + rel)
                literals = list(_string_literals_in_region(text, row + 1, close))
                for col in cols:
                    if col < len(literals):
                        add(literals[col], 'data:' + anchor.split()[0], False)
                begin = close + 1

    if rel == 'OptiScaler/low_latency/input/input_common.cpp':
        for m in re.finditer(r'\bInputCommon::output_unavailable\s*\([^;{}]*\)\s*\{', masked):
            close = find_matching(text, m.end() - 1, '{', '}')
            if close < 0:
                raise ValueError('unclosed output availability function')
            for lit in _string_literals_in_region(text, m.end(), close):
                add(lit, 'data:low-latency-tooltip', False)
        return found
    if rel == NR + 'NrNvfp4.h':
        table(r'ModelEntry\s+kModels\s*\[\s*\]', (0,))
        for lit in _string_literals_in_region(text, 0, len(text)):
            if lit[2] == "Unavailable preset":
                add(lit, 'data:ModelName', False)
        return found
    if rel == NR + 'DlssNr_Menu.cpp':
        table(r'WhereInfo\s+kWhere\s*\[[^\]]+\]', (0, 1, 2))
        for m in re.finditer(r'\btext\s*\+?=(?!=)', masked):
            end = masked.find(';', m.end())
            if end >= 0 and 'std::format' not in masked[m.end():end]:
                for lit in _string_literals_in_region(text, m.end(), end):
                    add(lit, 'nr:timing')
        return found

    for lit in _string_literals_in_region(text, 0, len(text)):
        if lit[2].startswith('\n\nAfter changing this option, please Save Settings.'):
            add(lit, 'menu:restart-hint')
        elif lit[2] == 'Per preset' and 'ratioOverride' in text[text.rfind('\n', 0, lit[0]):lit[0]]:
            add(lit, 'menu:ratio', False)
        elif lit[2] == ' (inactive)' and text[:lit[0]].rstrip().endswith('currentMethod.append('):
            add(lit, 'menu:inactive')
        elif lit[2] == ' or ' and 'upscalers | std::views::join_with' in text[text.rfind('\n', 0, lit[0]):lit[0]]:
            add(lit, 'menu:join')
    table(r'MenuBox\s+boxes\s*\[\s*\]', (1, 2))
    table(r'Tab\s+tabs\s*\[\s*\]', (1,))
    table(r'OverlayPreset\s+presets\s*\[\s*\]', (0, 1))
    table(r'std::pair<const\s+char\s*\*,\s*ImVec4>\s+presets\s*\[\s*\]', (0,))
    for match in re.finditer(r'\bScopedCard\s+\w+\s*\{', masked):
        end = find_matching(text, match.end() - 1, '{', '}')
        if end >= 0:
            for lit in _string_literals_in_region(text, match.end(), end):
                add(lit, 'card:title')

    # Return strings in UI-only functions/lambdas. Match a small set so
    # API names, enum spellings and config values keep their original bytes.
    for match in re.finditer(r'\breturn\b', masked):
        end = masked.find(';', match.end())
        if end < 0 or end - match.end() > 220:
            continue
        expr = masked[match.end():end].strip()
        if expr and not expr.startswith(('step ==', 'asi ?')):
            continue
        for lit in _string_literals_in_region(text, match.end(), end):
            if lit[2] in ('Unbound', 'Unknown', 'Off', 'Default', 'On', 'Quirks and ASI', 'Quirks'):
                add(lit, 'menu:display-return')
    for match in re.finditer(r'\bfgText\s*=(?!=)', masked):
        end = masked.find(';', match.end())
        if end >= 0:
            for lit in _string_literals_in_region(text, match.end(), end):
                if lit[2] == 'Flip Meter off':
                    add(lit, 'menu:fgText')
    return found


def patch_presr_display(text, filename):
    """Display-only consumers for catalogued tables. Original data stays intact."""
    loc = 'OptiScalerCN::Loc::'
    if filename == 'menu_common.cpp':
        for value in ('box.tab', 'box.name', 'overlayRowNames[row]', 'overlayRowTips[row]',
                      'presets[i].tip', 'presets[i].name'):
            # Match display calls, not e.g. BeginTable(box.tab, ...), strcmp, or ID storage.
            prefix = r'((?:ImGui::(?:Button|Checkbox|TextDisabled)|ShowTooltip)\((?:[^;\n]*?,\s*)?)'
            text = re.sub(prefix + re.escape(value) + r'(?=\s*[,)])',
                          lambda m: m[1] + loc + 'TC(' + value + ')', text)
        text = text.replace('ImGui::GetColorU32(ImGuiCol_Text), label);',
                            'ImGui::GetColorU32(ImGuiCol_Text), pluginTab ? label : ' + loc + 'TC(label));')
        text = text.replace('ShowTooltip(name);', 'ShowTooltip(' + loc + 'TC(name));')
        text = text.replace('opt.tooltip + "\\n\\n" + disabledReason',
                            loc + 'TL(opt.tooltip) + "\\n\\n" + disabledReason')
        text = text.replace('FSR4Models::Name(selectedModel.value()) : "Auto"',
                            'FSR4Models::Name(selectedModel.value()) : ' + loc + 'TC("Auto")')
        # Preserve the renderer's status values for comparisons and diagnostics.
        text = text.replace(' : status.TemporalDetail.c_str());',
                            ' : ' + loc + 'DS(status.TemporalDetail).c_str());')
        for field in ('FlipMetering', 'PluginCeiling'):
            text = text.replace(', status.' + field + ');',
                                ', ' + loc + 'DS(status.' + field + ').c_str());')
        # RenderStatusInfo compares ratioOverride to "Off". Translate inside
        # the drawing helper so the dimming logic still sees English.
        anchor = 'auto pair = [&](const char* label, const std::string& value, bool dim = false)'
        p = text.find(anchor)
        if p >= 0:
            q = text.index('};', p)
            block = text[p:q].replace('value.c_str()', loc + 'TL(value).c_str()')
            text = text[:p] + block + text[q:]
        text = text.replace('constexpr auto fsr3DebugViewTooltip = ' + loc, 'const auto fsr3DebugViewTooltip = ' + loc)
        # Some preset overlays choose an ASCII-only font. In Chinese mode
        # keep the selected font if suitable, otherwise keep the menu CJK font.
        anchor = '    if (!wanted.empty())\n    {\n        auto path = OverlayFontPath(wanted);'
        if anchor in text and 'cnOverlayPath' not in text:
            text = text.replace(anchor, '''    if (OptiScalerCN::Loc::IsChineseActive())
    {
        auto cnOverlayPath = wanted.empty() ? std::filesystem::path{} : OverlayFontPath(wanted);
        if (cnOverlayPath.empty() || !OptiScalerCN::Loc::detail::FontCoversCurrentChinese(cnOverlayPath))
            cnOverlayPath = OptiScalerCN::Loc::ResolveChineseFont();
        if (!cnOverlayPath.empty())
            gOverlayFont = io.Fonts->AddFontFromFileTTF(OptiScalerCN::Loc::PathUtf8(cnOverlayPath).c_str(),
                                                        fontSize, &fontConfig);
        return;
    }

''' + anchor, 1)
    if filename == 'DlssNr_Menu.cpp':
        text = re.sub(r'(?<!TC\()\bkWhere\[[^\]]+\]\.(name|brief|what)\b',
                      lambda m: loc + 'TC(' + m[0] + ')', text)
    if filename == 'DlssNr_MenuControls.cpp':
        text = text.replace('ImGui::GetID("Model resolution")',
                            'ImGui::GetID(' + loc + 'TC("Model resolution"))')
    if filename in ('DlssNr_MenuControls.cpp', 'DlssNr_MenuOverlay.cpp'):
        for value in ('model.name', 'DlssNr::Nvfp4::ModelName(preset)', 'DlssNr::Nvfp4::ModelName(other)',
                      'DlssNr::Nvfp4::ModelName(config->DlssNrPreset.value_or_default())'):
            text = re.sub(r'(?<!TC\()' + re.escape(value), lambda m: loc + 'TC(' + m[0] + ')', text)
    return text
