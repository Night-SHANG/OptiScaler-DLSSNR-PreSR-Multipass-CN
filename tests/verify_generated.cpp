#include "generated/Strings.generated.h"
#include "generated/Status.generated.h"
#include "generated/Glyphs.generated.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <set>
#include <string>

int main()
{
    using namespace OptiScalerCN::Generated;
    std::set<std::uint64_t> hashes;
    std::string_view prev;
    for (const auto& row : kTranslations) {
        assert(row.key && row.zh && *row.zh);
        assert(prev < std::string_view(row.key));
        assert(hashes.insert(row.source.value).second);
        prev = row.key;
    }
    std::string_view known = "Save Settings";
    const auto saved = std::find_if(std::begin(kTranslations), std::end(kTranslations),
                                    [&](const auto& row) { return known == row.source; });
    assert(saved != std::end(kTranslations));
    assert(std::string_view(saved->zh) == "保存设置");
    for (const auto& row : kStatusTranslations) {
        assert(row.source && row.text && *row.text);
        std::string input = row.source, expected = row.text;
        unsigned index = 0;
        while (row.pattern && input.find("{}") != std::string::npos) {
            const auto value = std::string("Field_") + std::to_string(++index);
            input.replace(input.find("{}"), 2, value);
            expected.replace(expected.find("{}"), 2, value);
        }
        assert(OptiScalerCN::Status::Translate(input, kStatusTranslations, false) == input);
        const auto translated = OptiScalerCN::Status::Translate(input, kStatusTranslations);
        if (translated != expected) {
            std::fprintf(stderr, "Status lookup mismatch for %s: %s instead of %s\n",
                         row.source, translated.c_str(), expected.c_str());
            return 1;
        }
    }
    std::printf("UI %zu status %zu glyphs %zu\n",
                std::size(kTranslations), std::size(kStatusTranslations), std::size(kGlyphs) - 1);
}
