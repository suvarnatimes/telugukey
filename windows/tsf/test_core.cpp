#include "telugu_core.hpp"

#include <cassert>
#include <iostream>
#include <string>
#include <vector>

using namespace telugukey;

int main(int argc, char** argv) {
    if (argc > 1) {
        Lexicon::instance().load_file(argv[1]);
    }

    struct Case {
        std::string in;
        std::string expected_utf8;
    };
    const std::vector<Case> cases = {
        {"namaskaaraM", "నమస్కారం"},
        {"telugu", "తెలుగు"},
        {"amma", "అమ్మ"},
        {"midhunam", "మిధునం"},
        {"ambaram", "అంబరం"},
        {"sambaram", "సంబరం"},
        {"edo", "ఎదొ"},
        {"Edo", "ఏదొ"},
        {"kshatriya", "క్షత్రియ"},
        {"\\laptop telugu", "laptop తెలుగు"},
    };

    for (const auto& c : cases) {
        std::string got = u16_to_utf8(transliterate_tanglish(c.in, true));
        if (got != c.expected_utf8) {
            std::cerr << "FAIL transliterate '" << c.in << "': got=" << got
                      << " expected=" << c.expected_utf8 << "\n";
            return 1;
        }
    }

    // Candidate checks
    {
        auto cands = get_candidates("sa", 6);
        assert(!cands.empty());
        assert(u16_to_utf8(cands.back()) == "sa");
        assert(u16_to_utf8(cands.front()) != "sa");
    }
    {
        auto cands = get_candidates("edo", 6);
        bool has_eedo = false;
        for (const auto& c : cands) {
            if (u16_to_utf8(c) == "ఏదో") has_eedo = true;
        }
        assert(has_eedo);
        assert(u16_to_utf8(cands.back()) == "edo");
    }
    {
        auto cands = get_candidates("thodu", 6);
        bool has_thodu = false;
        for (const auto& c : cands) {
            if (u16_to_utf8(c) == "తోడు") has_thodu = true;
        }
        assert(has_thodu);
        assert(u16_to_utf8(cands.back()) == "thodu");
    }
    {
        TeluguEngine eng(InputMode::Tanglish);
        for (char ch : std::string("telu")) {
            eng.process_key(std::string(1, ch));
        }
        assert(u16_to_utf8(eng.preedit_telugu()) == "తెలు");
        eng.process_key("BACKSPACE");
        assert(u16_to_utf8(eng.preedit_telugu()) == "తెల్");
        auto res = eng.process_key("SPACE");
        assert(u16_to_utf8(res.committed_text) == "తెల్");
        assert(eng.raw_buffer().empty());
    }
    {
        TeluguEngine eng(InputMode::Tanglish);
        assert(eng.cycle_mode() == InputMode::InScript);
        auto res = eng.process_key("k");
        assert(res.consumed && u16_to_utf8(res.insert_text) == "క");
        assert(eng.toggle_english_skip() == InputMode::English);
        assert(!eng.process_key("k").consumed);
        assert(eng.toggle_english_skip() == InputMode::InScript);
        assert(eng.cycle_mode() == InputMode::English);
        assert(eng.cycle_mode() == InputMode::Tanglish);
    }

    // Inline escape
    {
        TeluguEngine eng(InputMode::Tanglish);
        std::string out;
        for (char ch : std::string("\\laptop ")) {
            if (ch == ' ') {
                auto r = eng.process_key("SPACE");
                assert(!r.consumed);
            } else {
                auto r = eng.process_key(std::string(1, ch));
                if (r.consumed) {
                    if (r.backspaces > 0) out.resize(out.size() - r.backspaces);
                    out += u16_to_utf8(r.insert_text);
                }
            }
        }
        assert(out == "laptop");
    }

    std::cout << "All C++ TeluguCore assertions passed!\n";
    return 0;
}
