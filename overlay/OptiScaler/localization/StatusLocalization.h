#pragma once
// Display-only status localization. Never writes to renderer state or logs.
#include <string>
#include <string_view>
#include <vector>

namespace OptiScalerCN::Status
{
struct Entry { const char* source; const char* text; bool pattern; };

inline bool Match(std::string_view input, std::string_view pattern, std::vector<std::string_view>& values)
{
    values.clear();
    std::size_t at = 0, p = 0;
    while (true)
    {
        const auto hole = pattern.find("{}", p);
        const auto literal = pattern.substr(p, hole == std::string_view::npos ? hole : hole - p);
        if (input.substr(at, literal.size()) != literal) return false;
        at += literal.size();
        if (hole == std::string_view::npos) return at == input.size();
        p = hole + 2;
        const auto nextHole = pattern.find("{}", p);
        const auto nextLiteral = pattern.substr(p, nextHole == std::string_view::npos ? nextHole : nextHole - p);
        if (nextLiteral.empty() && nextHole != std::string_view::npos) return false;
        const auto end = nextLiteral.empty() ? input.size() : input.find(nextLiteral, at);
        if (end == std::string_view::npos || end == at) return false;
        values.push_back(input.substr(at, end - at));
        at = end;
    }
}

template<std::size_t N>
std::string Translate(std::string_view input, const Entry (&entries)[N], bool chinese = true, unsigned depth = 0)
{
    if (!chinese || depth > 3) return std::string(input);
    for (const auto& entry : entries)
        if (!entry.pattern && input == entry.source) return entry.text;
    for (const auto& entry : entries)
    {
        if (!entry.pattern) continue;
        std::vector<std::string_view> values;
        if (!Match(input, entry.source, values)) continue;
        std::string output;
        std::string_view translated(entry.text);
        std::size_t at = 0, value = 0;
        while (true)
        {
            const auto hole = translated.find("{}", at);
            output += translated.substr(at, hole == std::string_view::npos ? hole : hole - at);
            if (hole == std::string_view::npos) break;
            if (value >= values.size()) return std::string(input);
            // Only these containers wrap a second, first-party status message.
            // Never translate a preset name, path, device name, or vendor error.
            const std::string_view key(entry.source);
            const auto parameter = values[value++];
            if (key == "Calibration did not start: {}" ||
                key == "Calibration stopped: {} The settings are as they were." ||
                key == "Off after failure: {}" || key == "Off: {}" ||
                key == " (spatial fallback: {})" || key == " (spatial unavailable: {})" ||
                (value == 2 && (key == "Pass {}: {}" || key == "FP8 set {}: {}" || key == "launch {} {}")))
                output += Translate(parameter, entries, true, depth + 1);
            else
                output += parameter;
            at = hole + 2;
        }
        if (value == values.size()) return output;
    }
    return std::string(input);
}

// Independent passes append a per-pass resolution and an optional spatial
// diagnosis. Only split on the upstream separator, not arbitrary error text.
template<std::size_t N>
std::string PassChain(std::string_view input, const Entry (&entries)[N])
{
    std::string out;
    while (!input.empty())
    {
        const auto end = input.find("; Pass ");
        const auto part = input.substr(0, end);
        auto suffix = part.find(" (spatial ");
        if (suffix == std::string_view::npos) suffix = part.find(" (peripheral compression)");
        out += Translate(part.substr(0, suffix), entries);
        if (suffix != std::string_view::npos) out += Translate(part.substr(suffix), entries);
        if (end == std::string_view::npos) break;
        out += "; ";
        input.remove_prefix(end + 2);
    }
    return out;
}

// The calibrator appends independently formatted sentences, then a list of
// "name old -> new" slider values. Parse only this known, display-only result.
// A preset cannot contain a double quote; its text is kept opaque.
template<std::size_t N>
std::string Calibration(std::string_view input, const Entry (&entries)[N])
{
    constexpr std::string_view first = " measurements.";
    auto pos = input.find("\" with ");
    if (pos == std::string_view::npos || (pos = input.find(first, pos)) == std::string_view::npos)
        return std::string(input);
    pos += first.size();
    auto out = Translate(input.substr(0, pos), entries);
    auto rest = input.substr(pos);
    const auto consume = [&](std::string_view end) {
        const auto at = rest.find(end);
        if (at == std::string_view::npos) return false;
        const auto count = at + end.size();
        out += Translate(rest.substr(0, count), entries);
        rest.remove_prefix(count);
        return true;
    };
    if (rest.starts_with(" Likeness of the environment: "))
    {
        const auto second = rest.find(" Of the skin (");
        if (second == std::string_view::npos) return out + std::string(rest);
        const auto end = rest.find(" after.", second);
        if (end == std::string_view::npos) return out + std::string(rest);
        out += Translate(rest.substr(0, end + 7), entries);
        rest.remove_prefix(end + 7);
    }
    else if (rest.starts_with(" Likeness: ") && !consume(" after."))
        return out + std::string(rest);
    if (rest.starts_with(" (Two pictures of the preset to match: ") && !consume(".)"))
        return out + std::string(rest);
    while (!rest.empty())
    {
        if (rest.starts_with(" \"Separate skin / environment controls\" was switched on."))
        {
            consume(" switched on.");
            continue;
        }
        if (!rest.starts_with(' ')) break;
        rest.remove_prefix(1);
        out += ' ';
        const auto number = rest.find_first_of("-0123456789");
        const auto arrow = rest.find(" -> ");
        if (number == std::string_view::npos || arrow == std::string_view::npos || number >= arrow ||
            number < 2 || rest[number - 1] != ' ')
            return out + Translate(rest, entries);
        const auto end = rest.find_first_not_of("-0123456789.", arrow + 4);
        const auto n = end == std::string_view::npos ? rest.size() : end;
        out += Translate(rest.substr(0, number - 1), entries);
        out += rest.substr(number - 1, n - number + 1);
        rest.remove_prefix(n);
        if (rest.starts_with(',')) { out += ','; rest.remove_prefix(1); }
    }
    out += rest;
    return out;
}
} // namespace OptiScalerCN::Status
