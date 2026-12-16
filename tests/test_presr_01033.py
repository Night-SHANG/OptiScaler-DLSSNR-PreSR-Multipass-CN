import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from loclib import LOC, load_json, key_for_source
from ui_scan import find_ui_candidates
from localize_source import instrument_file, patch_dynamic_helpers, patch_status_display
from generate_cpp import render_header

RULES = load_json(LOC / "scanner-rules.json")
MENU = 'OptiScaler/menu/menu_common.cpp'
NR = 'OptiScaler/dlssnr/'

class TestPreSR01033(unittest.TestCase):
    def translated(self, src, rel=MENU):
        with TemporaryDirectory() as d:
            path = Path(d) / Path(rel).name
            path.write_text(src, encoding='utf-8')
            keys = {c.source:key_for_source(c.source) for c in find_ui_candidates(src, rel, RULES)}
            instrument_file(path, rel, RULES, keys)
            patch_dynamic_helpers(path)
            patch_status_display(path)
            return path.read_text(encoding='utf-8')

    def test_data_table_labels_only(self):
        src = '''static const MenuBox boxes[] = {
           { "upscaler", "Upscaling", "Upscalers", [](X& x){ Log("wrong"); } },
           { "latency_mode", "Latency", "Low Latency", 0 }
        };
        static const Tab tabs[] = { { "main", "Status" }, { "system", "Textures" } };
        static const OverlayPreset presets[] = { { "Classic", "A preset", "Font=foo;Rows=fps" } };
        '''
        self.assertEqual({c.source for c in find_ui_candidates(src, MENU, RULES)},
                         {"Upscaling", "Upscalers", "Latency", "Low Latency", "Status", "Textures", "Classic", "A preset"})
        self.assertFalse(any(c.rewrite for c in find_ui_candidates(src, MENU, RULES)))
        out = self.translated(src + '''
        ImGui::TextDisabled("%s", box.tab);
        bool x = ImGui::Checkbox(box.name, &on);
        if (strcmp(tabs[i].label, requestedMenuTab) == 0) return;
        drawList->AddText(p, ImGui::GetColorU32(ImGuiCol_Text), label);
        ImGui::Button(presets[i].name, size); ShowTooltip(presets[i].tip);
        ''')
        for name in ('box.tab', 'box.name', 'label', 'presets[i].name', 'presets[i].tip'):
            self.assertIn('OptiScalerCN::Loc::TC(' + name + ')', out)
        self.assertIn('strcmp(tabs[i].label, requestedMenuTab)', out)
        self.assertIn('Font=foo;Rows=fps', out)

    def test_helpers_and_config_identifiers(self):
        src = '''const char* stored[] = { "Auto", "Retarget", "Ptx" };
        const char* options[] = { "Auto", "Trial" };
        const char* selected = stored[i];
        ScopedCard card { "Settings" };
        ConfigCheckbox("Turn on", config->Setting, "What it does", true);
        ShowTooltip(enabled ? "Yes" : "No");
        RenderFGModeSlider(ctx,"Max Frame Gen###xefgMode",0,nullptr,"Meter");
        inputOptions = { { FGInput::NoFG, "None", "Tooltip text" } };
        const auto closeLabel = "Close";
        '''
        out = self.translated(src)
        self.assertIn('stored[] = { "Auto", "Retarget", "Ptx" }', out)
        for label in ('Auto','Trial','Settings','Turn on','What it does','Yes','No','Meter','Max Frame Gen###xefgMode','Close'):
            self.assertIn('Loc::T("' + key_for_source(label) + '"', out)
        self.assertIn('Tooltip text', {c.source for c in find_ui_candidates(src, MENU, RULES)})
        self.assertIn('FGInput::NoFG, "None", "Tooltip text"', out)

    def test_nr_placement_data_and_model(self):
        src = '''constexpr WhereInfo kWhere[(int) Where::Count] = {
        { "Before", "before", "Shown before" }, { "After", "after", "Shown after" } };
        ImGui::Selectable(kWhere[i].name, i == chosen);
        ImGui::TextWrapped("%s", kWhere[(int) where].what);
        ImGui::CollapsingHeader(std::format("Where NR runs: {}###where", kWhere[(int) where].brief).c_str());
        std::string text = vulkan ? "Running natively on Vulkan" : "Running";
        text += std::format(": NR {:.2f} ms", ms.value());
        '''
        labels = {c.source for c in find_ui_candidates(src, NR+'DlssNr_Menu.cpp', RULES)}
        self.assertTrue({'Before','before','Shown before','Shown after','Running',': NR {:.2f} ms'} <= labels)
        out = self.translated(src, NR + 'DlssNr_Menu.cpp')
        self.assertEqual(out.count('Loc::F('), 2)
        self.assertEqual(out.count('Loc::TC(kWhere['), 3)
        self.assertIn('constexpr WhereInfo', out)
        data = 'inline constexpr ModelEntry kModels[] = { { 0, "Auto" }, { 1, "FP8 Original" } };'
        found = find_ui_candidates(data, NR + 'NrNvfp4.h', RULES)
        self.assertEqual({c.source for c in found}, {'Auto','FP8 Original'})
        self.assertFalse(any(c.rewrite for c in found))

    def test_overlay_init_and_preset_status(self):
        out = self.translated('''static const char* overlayRowTips[] = { "Row tip" };
        ShowTooltip(overlayRowTips[row]);''')
        self.assertIn('overlayRowTips[] = { "Row tip" }', out)
        self.assertIn('Loc::TC(overlayRowTips[row])', out)
        out = self.translated('''PresetCombo("Preset", names, selected);
        Done(state, Presets::Load(selected, *config), std::format("Loaded {}.", selected));
        ImGui::TextWrapped("%s", state.message.c_str());
        ImGui::TextWrapped("%s", report.text.c_str());''', NR + 'DlssNr_MenuPresets.cpp')
        self.assertIn('PresetCombo(OptiScalerCN::Loc::T(', out)
        self.assertIn('Loc::F(', out)
        self.assertIn('Loc::DS(state.message)', out)
        self.assertIn('Loc::DS(report.text)', out)

    def test_combined_glyph_inventory(self):
        from generate_cpp import render_glyph_header
        out = render_glyph_header(
            {'entries':{'a':{'source_hash':'ok'}, 'b':{'source_hash':'old','obsolete':True}}},
            {'entries':{'a':{'source_hash':'ok','text':'一\0二\0','state':'machine_translated'},
                        'b':{'source_hash':'old','text':'坏','state':'reviewed'}}},
            {'entries':[{'text':'三'}]})
        for c in '一二三':
            self.assertIn(f'0x{ord(c):04x}',out)
        self.assertNotIn(f'0x{ord("坏"):04x}',out)

    def test_dev_spoofing_ratio_and_help_markers(self):
        source = """
        spoofingText = enabled ? "On + Ext" : "Just Ext";
        currentIntCountStr = "Default";
        modeStr = "Off";
        currentMethod.append(" (inactive)");
        auto joined = upscalers | std::views::join_with(std::string { " or " });
        ShowHelpMarker(dx11 ? "D3D12 only" : "Track resources");
        LOG_DEBUG("Do not translate", " (inactive)");
        """
        candidates = find_ui_candidates(source, MENU, RULES)
        self.assertEqual([c.source for c in candidates], [
            "On + Ext", "Just Ext", "Default", "Off", " (inactive)", " or ",
            "D3D12 only", "Track resources"])
        self.assertEqual(self.translated(source).count("OptiScalerCN::Loc::T("), 8)

if __name__ == '__main__': unittest.main()
