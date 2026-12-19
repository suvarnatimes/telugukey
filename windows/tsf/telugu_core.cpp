#include "telugu_core.hpp"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <mutex>
#include <unordered_set>

namespace telugukey {

namespace {

constexpr char16_t VIRAMA = u'\u0C4D';
constexpr char16_t ANUSVARA = u'\u0C02';
constexpr char16_t VISARGA = u'\u0C03';
constexpr char16_t CHANDRABINDU = u'\u0C01';

inline bool is_ascii_alnum(char c) {
    return std::isalnum(static_cast<unsigned char>(c)) != 0;
}

inline bool is_ascii_alpha(char c) {
    return std::isalpha(static_cast<unsigned char>(c)) != 0;
}

inline bool is_ascii_digit(char c) {
    return std::isdigit(static_cast<unsigned char>(c)) != 0;
}

inline bool is_ascii_space(char c) {
    return std::isspace(static_cast<unsigned char>(c)) != 0;
}

inline char to_lower_ascii(char c) {
    return static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
}

inline std::string to_lower_str(const std::string& s) {
    std::string out = s;
    for (char& c : out) {
        c = to_lower_ascii(c);
    }
    return out;
}

inline bool starts_with_at(const std::string& text, size_t pos, const char* pat) {
    size_t i = 0;
    while (pat[i] != '\0') {
        if (pos + i >= text.size() || text[pos + i] != pat[i]) {
            return false;
        }
        ++i;
    }
    return true;
}

struct MappingEntry {
    const char* key;
    const char16_t* val;
};

// Ordered longest-key-first so greedy matching matches core/telugu_engine.py
const MappingEntry kModifiers[] = {
    {"M", u"\u0C02"},
    {"H", u"\u0C03"},
    {"@", u"\u0C01"},
};

const MappingEntry kConsonants[] = {
    {"ksh", u"\u0C15\u0C4D\u0C37"},
    {"chh", u"\u0C1B"},
    {"shh", u"\u0C37"},
    {"jny", u"\u0C1C\u0C4D\u0C1E"},
    {"kh", u"\u0C16"},
    {"gh", u"\u0C18"},
    {"~n", u"\u0C19"},
    {"ch", u"\u0C1A"},
    {"Ch", u"\u0C1B"},
    {"jh", u"\u0C1D"},
    {"nj", u"\u0C1E"},
    {"Th", u"\u0C20"},
    {"Dh", u"\u0C22"},
    {"th", u"\u0C25"},
    {"dh", u"\u0C27"},
    {"ph", u"\u0C2B"},
    {"bh", u"\u0C2D"},
    {"rr", u"\u0C31"},
    {"sh", u"\u0C36"},
    {"Sh", u"\u0C37"},
    {"tr", u"\u0C24\u0C4D\u0C30"},
    {"gy", u"\u0C1C\u0C4D\u0C1E"},
    {"k", u"\u0C15"},
    {"K", u"\u0C16"},
    {"q", u"\u0C15"},
    {"g", u"\u0C17"},
    {"G", u"\u0C18"},
    {"c", u"\u0C1A"},
    {"C", u"\u0C1B"},
    {"j", u"\u0C1C"},
    {"J", u"\u0C1D"},
    {"z", u"\u0C1C"},
    {"T", u"\u0C1F"},
    {"D", u"\u0C21"},
    {"N", u"\u0C23"},
    {"t", u"\u0C24"},
    {"d", u"\u0C26"},
    {"n", u"\u0C28"},
    {"p", u"\u0C2A"},
    {"P", u"\u0C2B"},
    {"f", u"\u0C2B"},
    {"b", u"\u0C2C"},
    {"B", u"\u0C2D"},
    {"m", u"\u0C2E"},
    {"y", u"\u0C2F"},
    {"r", u"\u0C30"},
    {"l", u"\u0C32"},
    {"L", u"\u0C33"},
    {"v", u"\u0C35"},
    {"w", u"\u0C35"},
    {"S", u"\u0C36"},
    {"s", u"\u0C38"},
    {"h", u"\u0C39"},
    {"x", u"\u0C15\u0C4D\u0C37"},
};

struct VowelEntry {
    const char* key;
    const char16_t* vowel;
    const char16_t* matra;
};

// Ordered longest-key-first
const VowelEntry kVowels[] = {
    {"aa", u"\u0C06", u"\u0C3E"},
    {"ii", u"\u0C08", u"\u0C40"},
    {"ee", u"\u0C08", u"\u0C40"},
    {"uu", u"\u0C0A", u"\u0C42"},
    {"oo", u"\u0C0A", u"\u0C42"},
    {"Ru", u"\u0C0B", u"\u0C43"},
    {"RU", u"\u0C60", u"\u0C44"},
    {"ae", u"\u0C0F", u"\u0C47"},
    {"ea", u"\u0C0F", u"\u0C47"},
    {"ai", u"\u0C10", u"\u0C48"},
    {"ei", u"\u0C10", u"\u0C48"},
    {"oe", u"\u0C13", u"\u0C4B"},
    {"oa", u"\u0C13", u"\u0C4B"},
    {"au", u"\u0C14", u"\u0C4C"},
    {"ou", u"\u0C14", u"\u0C4C"},
    {"a", u"\u0C05", u""},
    {"A", u"\u0C06", u"\u0C3E"},
    {"i", u"\u0C07", u"\u0C3F"},
    {"I", u"\u0C08", u"\u0C40"},
    {"u", u"\u0C09", u"\u0C41"},
    {"U", u"\u0C0A", u"\u0C42"},
    {"R", u"\u0C0B", u"\u0C43"},
    {"e", u"\u0C0E", u"\u0C46"},
    {"E", u"\u0C0F", u"\u0C47"},
    {"o", u"\u0C12", u"\u0C4A"},
    {"O", u"\u0C13", u"\u0C4B"},
};

const std::unordered_map<char, std::u16string>& get_inscript_map() {
    static const std::unordered_map<char, std::u16string> kMap = {
        {'1', u"\u0C67"}, {'2', u"\u0C68"}, {'3', u"\u0C69"}, {'4', u"\u0C6A"}, {'5', u"\u0C6B"},
        {'6', u"\u0C6C"}, {'7', u"\u0C6D"}, {'8', u"\u0C6E"}, {'9', u"\u0C6F"}, {'0', u"\u0C66"},
        {'#', u"\u0C4D"}, {'$', u"\u20B9"}, {'%', u"\u0C1C\u0C4D\u0C1E"}, {'^', u"\u0C24\u0C4D\u0C30"},
        {'&', u"\u0C15\u0C4D\u0C37"}, {'*', u"\u0C36\u0C4D\u0C30"}, {'_', u"\u0C03"}, {'=', u"\u0C43"},
        {'+', u"\u0C0B"},
        {'q', u"\u0C4C"}, {'Q', u"\u0C14"}, {'w', u"\u0C48"}, {'W', u"\u0C10"},
        {'e', u"\u0C3E"}, {'E', u"\u0C06"}, {'r', u"\u0C40"}, {'R', u"\u0C08"},
        {'t', u"\u0C42"}, {'T', u"\u0C0A"}, {'y', u"\u0C2C"}, {'Y', u"\u0C2D"},
        {'u', u"\u0C39"}, {'U', u"\u0C19"}, {'i', u"\u0C17"}, {'I', u"\u0C18"},
        {'o', u"\u0C26"}, {'O', u"\u0C27"}, {'p', u"\u0C1C"}, {'P', u"\u0C1D"},
        {'a', u"\u0C4B"}, {'A', u"\u0C13"}, {'s', u"\u0C47"}, {'S', u"\u0C0F"},
        {'d', u"\u0C4D"}, {'D', u"\u0C05"}, {'f', u"\u0C3F"}, {'F', u"\u0C07"},
        {'g', u"\u0C41"}, {'G', u"\u0C09"}, {'h', u"\u0C2A"}, {'H', u"\u0C2B"},
        {'j', u"\u0C30"}, {'J', u"\u0C31"}, {'k', u"\u0C15"}, {'K', u"\u0C16"},
        {'l', u"\u0C24"}, {'L', u"\u0C25"}, {';', u"\u0C1A"}, {':', u"\u0C1B"},
        {'\'', u"\u0C1F"}, {'"', u"\u0C20"},
        {'z', u"\u0C46"}, {'Z', u"\u0C0E"}, {'x', u"\u0C02"}, {'X', u"\u0C01"},
        {'c', u"\u0C2E"}, {'C', u"\u0C23"}, {'v', u"\u0C28"}, {'V', u"\u0C28"},
        {'b', u"\u0C35"}, {'B', u"\u0C35"}, {'n', u"\u0C32"}, {'N', u"\u0C33"},
        {'m', u"\u0C38"}, {'M', u"\u0C36"}, {'<', u"\u0C37"}, {'>', u"\u0964"},
        {'[', u"\u0C21"}, {'{', u"\u0C22"}, {']', u"\u0C1E"}, {'}', u"\u0C23"},
    };
    return kMap;
}

const std::unordered_map<std::string, std::vector<std::string>>& get_consonant_alts() {
    static const std::unordered_map<std::string, std::vector<std::string>> kAlts = {
        {"s", {"sh", "Sh"}}, {"sh", {"s", "Sh"}}, {"S", {"s", "Sh"}},
        {"Sh", {"sh", "s"}}, {"shh", {"sh", "s"}},
        {"t", {"T", "th", "Th"}}, {"th", {"t", "Th", "T"}},
        {"T", {"t", "Th", "th"}}, {"Th", {"T", "th", "t"}},
        {"d", {"D", "dh", "Dh"}}, {"dh", {"d", "Dh", "D"}},
        {"D", {"d", "Dh", "dh"}}, {"Dh", {"D", "dh", "d"}},
        {"n", {"N", "nj"}}, {"N", {"n"}},
        {"l", {"L"}}, {"L", {"l"}},
        {"k", {"kh"}}, {"kh", {"k"}}, {"K", {"k"}},
        {"g", {"gh"}}, {"gh", {"g"}}, {"G", {"g"}},
        {"ch", {"chh"}}, {"c", {"chh"}}, {"chh", {"ch"}}, {"Ch", {"ch"}}, {"C", {"ch"}},
        {"j", {"jh"}}, {"jh", {"j"}}, {"J", {"j"}},
        {"p", {"ph"}}, {"ph", {"p"}}, {"P", {"p"}},
        {"b", {"bh"}}, {"bh", {"b"}}, {"B", {"b"}},
        {"r", {"rr"}}, {"rr", {"r"}},
    };
    return kAlts;
}

const std::unordered_map<std::string, std::vector<std::string>>& get_vowel_alts() {
    static const std::unordered_map<std::string, std::vector<std::string>> kAlts = {
        {"a", {"aa"}}, {"aa", {"a"}}, {"A", {"a"}},
        {"i", {"ee"}}, {"ii", {"i"}}, {"ee", {"i"}}, {"I", {"i"}},
        {"u", {"uu"}}, {"uu", {"u"}}, {"oo", {"u"}}, {"U", {"u"}},
        {"e", {"ae"}}, {"ae", {"e"}}, {"ea", {"e"}}, {"E", {"e"}},
        {"o", {"oe"}}, {"oe", {"o"}}, {"oa", {"o"}}, {"O", {"o"}},
    };
    return kAlts;
}

const VowelEntry* find_vowel(const std::string& key) {
    for (const auto& v : kVowels) {
        if (key == v.key) return &v;
    }
    return nullptr;
}

const MappingEntry* find_consonant(const std::string& key) {
    for (const auto& c : kConsonants) {
        if (key == c.key) return &c;
    }
    return nullptr;
}

bool in_char_set(char ch, const char* chars) {
    for (int i = 0; chars[i] != '\0'; ++i) {
        if (chars[i] == ch) return true;
    }
    return false;
}

std::mutex g_lex_mutex;

void add_unique(std::vector<std::u16string>& bucket,
                std::unordered_set<std::u16string>& seen,
                const std::u16string& candidate,
                size_t limit) {
    if (!candidate.empty() && seen.find(candidate) == seen.end() && bucket.size() < limit) {
        seen.insert(candidate);
        bucket.push_back(candidate);
    }
}

}  // namespace

std::u16string utf8_to_u16(const std::string& s) {
    std::u16string out;
    out.reserve(s.size());
    size_t i = 0;
    const size_t n = s.size();
    while (i < n) {
        uint32_t cp = 0;
        unsigned char c = static_cast<unsigned char>(s[i]);
        if (c < 0x80) {
            cp = c;
            ++i;
        } else if ((c & 0xE0) == 0xC0 && i + 1 < n) {
            cp = ((c & 0x1F) << 6) | (static_cast<unsigned char>(s[i + 1]) & 0x3F);
            i += 2;
        } else if ((c & 0xF0) == 0xE0 && i + 2 < n) {
            cp = ((c & 0x0F) << 12) |
                 ((static_cast<unsigned char>(s[i + 1]) & 0x3F) << 6) |
                 (static_cast<unsigned char>(s[i + 2]) & 0x3F);
            i += 3;
        } else if ((c & 0xF8) == 0xF0 && i + 3 < n) {
            cp = ((c & 0x07) << 18) |
                 ((static_cast<unsigned char>(s[i + 1]) & 0x3F) << 12) |
                 ((static_cast<unsigned char>(s[i + 2]) & 0x3F) << 6) |
                 (static_cast<unsigned char>(s[i + 3]) & 0x3F);
            i += 4;
        } else {
            cp = c;
            ++i;
        }

        if (cp <= 0xFFFF) {
            out.push_back(static_cast<char16_t>(cp));
        } else {
            cp -= 0x10000;
            out.push_back(static_cast<char16_t>(0xD800 + (cp >> 10)));
            out.push_back(static_cast<char16_t>(0xDC00 + (cp & 0x3FF)));
        }
    }
    return out;
}

std::string u16_to_utf8(const std::u16string& s) {
    std::string out;
    out.reserve(s.size() * 3);
    size_t i = 0;
    while (i < s.size()) {
        uint32_t cp = s[i++];
        if (cp >= 0xD800 && cp <= 0xDBFF && i < s.size()) {
            uint32_t lo = s[i];
            if (lo >= 0xDC00 && lo <= 0xDFFF) {
                cp = 0x10000 + (((cp - 0xD800) << 10) | (lo - 0xDC00));
                ++i;
            }
        }
        if (cp < 0x80) {
            out.push_back(static_cast<char>(cp));
        } else if (cp < 0x800) {
            out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else if (cp < 0x10000) {
            out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else {
            out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        }
    }
    return out;
}

std::u16string inscript_lookup(char ch) {
    const auto& mp = get_inscript_map();
    auto it = mp.find(ch);
    if (it != mp.end()) {
        return it->second;
    }
    return {};
}

std::vector<Token> tokenize_tanglish(const std::string& text) {
    std::vector<Token> tokens;
    size_t i = 0;
    const size_t n = text.size();
    while (i < n) {
        char ch = text[i];
        if (is_ascii_space(ch) || (!is_ascii_alnum(ch) && ch != '~' && ch != '@')) {
            tokens.push_back({Token::Kind::Raw, std::string(1, ch)});
            ++i;
            continue;
        }
        bool matched = false;
        for (const auto& m : kModifiers) {
            if (starts_with_at(text, i, m.key)) {
                tokens.push_back({Token::Kind::Modifier, m.key});
                i += std::char_traits<char>::length(m.key);
                matched = true;
                break;
            }
        }
        if (matched) continue;

        for (const auto& c : kConsonants) {
            if (starts_with_at(text, i, c.key)) {
                tokens.push_back({Token::Kind::Consonant, c.key});
                i += std::char_traits<char>::length(c.key);
                matched = true;
                break;
            }
        }
        if (matched) continue;

        for (const auto& v : kVowels) {
            if (starts_with_at(text, i, v.key)) {
                tokens.push_back({Token::Kind::Vowel, v.key});
                i += std::char_traits<char>::length(v.key);
                matched = true;
                break;
            }
        }
        if (matched) continue;

        tokens.push_back({Token::Kind::Raw, std::string(1, ch)});
        ++i;
    }
    return tokens;
}

std::u16string transliterate_tanglish(const std::string& text, bool auto_sunna) {
    std::u16string out;
    size_t i = 0;
    const size_t n = text.size();
    bool pending_virama = false;
    bool in_word = false;

    while (i < n) {
        char ch = text[i];

        if (ch == '\\') {
            pending_virama = false;
            in_word = false;
            ++i;
            if (i < n && text[i] == '\\') {
                out.push_back(u'\\');
                ++i;
                continue;
            }
            while (i < n && !is_ascii_space(text[i])) {
                out.push_back(static_cast<char16_t>(static_cast<unsigned char>(text[i])));
                ++i;
            }
            continue;
        }

        if (is_ascii_space(ch) || (!is_ascii_alnum(ch) && ch != '~' && ch != '@')) {
            pending_virama = false;
            in_word = false;
            out.push_back(static_cast<char16_t>(static_cast<unsigned char>(ch)));
            ++i;
            continue;
        }

        if (auto_sunna && in_word && !pending_virama) {
            char next_ch = (i + 1 < n) ? text[i + 1] : '\0';
            bool is_word_end = (i + 1 == n) || is_ascii_space(next_ch) ||
                               (!is_ascii_alnum(next_ch) && next_ch != '~' && next_ch != '@');
            if (ch == 'm' && (i == 0 || (text[i - 1] != 'm' && text[i - 1] != 'M'))) {
                if (is_word_end || in_char_set(next_ch, "bBpPfkKgGcCjJzTDtdshS")) {
                    out.push_back(ANUSVARA);
                    pending_virama = false;
                    ++i;
                    continue;
                }
            } else if (ch == 'n' && (i == 0 || (text[i - 1] != 'n' && text[i - 1] != 'N'))) {
                if (next_ch != '\0' && in_char_set(next_ch, "kKgGcCjJzTDtd")) {
                    out.push_back(ANUSVARA);
                    pending_virama = false;
                    ++i;
                    continue;
                }
            }
        }

        bool matched = false;
        for (const auto& m : kModifiers) {
            if (starts_with_at(text, i, m.key)) {
                pending_virama = false;
                in_word = true;
                out += m.val;
                i += std::char_traits<char>::length(m.key);
                matched = true;
                break;
            }
        }
        if (matched) continue;

        for (const auto& c : kConsonants) {
            if (starts_with_at(text, i, c.key)) {
                out += c.val;
                out.push_back(VIRAMA);
                pending_virama = true;
                in_word = true;
                i += std::char_traits<char>::length(c.key);
                matched = true;
                break;
            }
        }
        if (matched) continue;

        for (const auto& v : kVowels) {
            if (starts_with_at(text, i, v.key)) {
                if (pending_virama && !out.empty() && out.back() == VIRAMA) {
                    out.pop_back();
                    out += v.matra;
                } else {
                    out += v.vowel;
                }
                pending_virama = false;
                in_word = true;
                i += std::char_traits<char>::length(v.key);
                matched = true;
                break;
            }
        }
        if (matched) continue;

        pending_virama = false;
        in_word = false;
        out.push_back(static_cast<char16_t>(static_cast<unsigned char>(ch)));
        ++i;
    }
    return out;
}

std::string fuzzy_tanglish_key(const std::string& word) {
    struct Rule {
        const char* src_lower;
        const char* dst;
        bool is_vow;
    };
    static const Rule kRules[] = {
        {"ksh", "x", false}, {"chh", "c", false}, {"shh", "s", false},
        {"ch", "c", false},  {"kh", "k", false},  {"gh", "g", false},
        {"jh", "j", false},  {"th", "t", false},  {"dh", "d", false},
        {"ph", "p", false},  {"bh", "b", false},  {"sh", "s", false},
        {"nj", "n", false},  {"~n", "n", false},
        {"aa", "a", true},   {"ee", "i", true},   {"ii", "i", true},
        {"oo", "u", true},   {"uu", "u", true},   {"ae", "e", true},
        {"ea", "e", true},   {"oe", "o", true},   {"oa", "o", true},
        {"ai", "ai", true},  {"ei", "ai", true},  {"au", "au", true},
        {"ou", "au", true},  {"ru", "ru", true},
    };

    size_t start = 0;
    size_t end = word.size();
    while (start < end && is_ascii_space(word[start])) ++start;
    while (end > start && is_ascii_space(word[end - 1])) --end;
    const std::string s = word.substr(start, end - start);
    const std::string low = to_lower_str(s);

    std::string out;
    size_t i = 0;
    const size_t n = s.size();
    bool in_word = false;
    bool after_vowel = false;

    while (i < n) {
        char ch = s[i];
        if (ch == 'M') {
            out.push_back('M');
            after_vowel = false;
            in_word = true;
            ++i;
            continue;
        }
        bool matched = false;
        for (const auto& r : kRules) {
            if (starts_with_at(low, i, r.src_lower)) {
                out += r.dst;
                after_vowel = r.is_vow;
                in_word = true;
                i += std::char_traits<char>::length(r.src_lower);
                matched = true;
                break;
            }
        }
        if (matched) continue;

        char c = to_lower_ascii(ch);
        char next_c = (i + 1 < n) ? to_lower_ascii(s[i + 1]) : '\0';
        if (in_word && after_vowel) {
            if (c == 'm' && (i + 1 == n || (next_c != '\0' && in_char_set(next_c, "bpfgcjtTdDsShk")))) {
                out.push_back('M');
                after_vowel = false;
                ++i;
                continue;
            }
            if (c == 'n' && next_c != '\0' && in_char_set(next_c, "kgcjtd")) {
                out.push_back('M');
                after_vowel = false;
                ++i;
                continue;
            }
        }

        if (c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u') {
            out.push_back(c);
            after_vowel = true;
            in_word = true;
        } else if (is_ascii_alpha(c)) {
            char mapped = c;
            if (c == 'f') mapped = 'p';
            else if (c == 'w') mapped = 'v';
            else if (c == 'z') mapped = 'j';
            else if (c == 'q') mapped = 'k';
            out.push_back(mapped);
            after_vowel = false;
            in_word = true;
        }
        ++i;
    }

    std::string collapsed;
    collapsed.reserve(out.size());
    for (char c : out) {
        if (!collapsed.empty() && c == collapsed.back() && std::islower(static_cast<unsigned char>(c))) {
            continue;
        }
        collapsed.push_back(c);
    }
    return collapsed;
}

Lexicon& Lexicon::instance() {
    static Lexicon inst;
    return inst;
}

void Lexicon::load_file(const std::string& utf8_path) {
    std::lock_guard<std::mutex> lock(g_lex_mutex);
    if (loaded_) return;

    std::ifstream in(utf8_path, std::ios::binary);
    if (!in.is_open()) {
        loaded_ = true;
        return;
    }
    ordered_words_.reserve(1024);
    exact_words_.reserve(1024);
    fuzzy_words_.reserve(1024);
    lex_exact_.reserve(16384);
    lex_prefix_.reserve(16384);

    std::string line;
    size_t lex_idx = 0;
    while (std::getline(in, line)) {
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        if (line.size() < 3) continue;

        if (line[0] == 'W' && line[1] == '\t') {
            size_t t1 = 1;
            size_t t2 = line.find('\t', t1 + 1);
            size_t t3 = (t2 != std::string::npos) ? line.find('\t', t2 + 1) : std::string::npos;
            if (t2 == std::string::npos || t3 == std::string::npos) continue;
            std::string lk = line.substr(t1 + 1, t2 - t1 - 1);
            std::string fk = line.substr(t2 + 1, t3 - t2 - 1);
            std::u16string val = utf8_to_u16(line.substr(t3 + 1));
            if (exact_words_.find(lk) == exact_words_.end()) {
                ordered_words_.emplace_back(lk, val);
                exact_words_[lk] = val;
            }
            auto& fb = fuzzy_words_[fk];
            if (std::find(fb.begin(), fb.end(), val) == fb.end()) {
                fb.push_back(val);
            }
        } else if (line[0] == 'L' && line[1] == '\t') {
            size_t t1 = 1;
            size_t t2 = line.find('\t', t1 + 1);
            if (t2 == std::string::npos) continue;
            std::string sk = line.substr(t1 + 1, t2 - t1 - 1);
            std::u16string val = utf8_to_u16(line.substr(t2 + 1));
            auto& eb = lex_exact_[sk];
            if (eb.size() < 6) {
                eb.push_back(val);
            }
            if (lex_idx < 18000) {
                for (size_t plen : {size_t(3), size_t(4), size_t(5)}) {
                    if (sk.size() >= plen) {
                        auto& pb = lex_prefix_[sk.substr(0, plen)];
                        if (pb.size() < 6) {
                            pb.push_back(val);
                        }
                    }
                }
            }
            ++lex_idx;
        }
    }
    loaded_ = true;
}

std::vector<std::u16string> get_candidates(const std::string& raw_buffer, int max_results) {
    if (raw_buffer.empty()) return {};

    if (raw_buffer[0] == '\\') {
        std::string w = raw_buffer.substr(1);
        if (w.empty()) return {};
        return {utf8_to_u16(w)};
    }

    if (max_results < 2) max_results = 2;
    const size_t telugu_limit = static_cast<size_t>(max_results - 1);

    const std::u16string raw_u16 = utf8_to_u16(raw_buffer);
    const std::u16string primary = transliterate_tanglish(raw_buffer, true);

    std::vector<std::u16string> cands;
    std::unordered_set<std::u16string> seen;
    seen.insert(raw_u16);

    if (primary != raw_u16) {
        seen.insert(primary);
        cands.push_back(primary);
    }

    const auto tokens = tokenize_tanglish(raw_buffer);
    const Lexicon& lex = Lexicon::instance();
    const std::string lower_buf = to_lower_str(raw_buffer);
    const std::string fuzzy_buf = fuzzy_tanglish_key(raw_buffer);

    const std::u16string literal = transliterate_tanglish(raw_buffer, false);
    if (literal != primary) {
        add_unique(cands, seen, literal, telugu_limit);
    }

    const auto& exact_words = lex.exact_words();
    const auto ew_it = exact_words.find(lower_buf);
    if (ew_it != exact_words.end()) {
        add_unique(cands, seen, ew_it->second, telugu_limit);
    }

    if (lower_buf.size() >= 3) {
        const auto fw_it = lex.fuzzy_words().find(fuzzy_buf);
        if (fw_it != lex.fuzzy_words().end()) {
            for (const auto& w : fw_it->second) {
                add_unique(cands, seen, w, telugu_limit);
            }
        }
        const auto le_it = lex.lex_exact().find(fuzzy_buf);
        if (le_it != lex.lex_exact().end()) {
            for (const auto& w : le_it->second) {
                add_unique(cands, seen, w, telugu_limit);
            }
        }

        int lex_hits = 0;
        for (const auto& kv : lex.ordered_words()) {
            if (lex_hits >= 2 || cands.size() >= telugu_limit) break;
            if (kv.first.rfind(lower_buf, 0) == 0) {
                size_t before = cands.size();
                add_unique(cands, seen, kv.second, telugu_limit);
                if (cands.size() > before) ++lex_hits;
            }
        }
        for (size_t plen : {size_t(5), size_t(4), size_t(3)}) {
            if (fuzzy_buf.size() >= plen) {
                auto lp_it = lex.lex_prefix().find(fuzzy_buf.substr(0, plen));
                if (lp_it != lex.lex_prefix().end()) {
                    for (const auto& w : lp_it->second) {
                        if (lex_hits >= 3 || cands.size() >= telugu_limit) break;
                        size_t before = cands.size();
                        add_unique(cands, seen, w, telugu_limit);
                        if (cands.size() > before) ++lex_hits;
                    }
                }
            }
        }
    }

    const auto& v_alts = get_vowel_alts();
    const auto& c_alts = get_consonant_alts();

    // Single bare vowel
    if (tokens.size() == 1 && tokens[0].kind == Token::Kind::Vowel) {
        auto it = v_alts.find(tokens[0].text);
        if (it != v_alts.end()) {
            for (const auto& alt : it->second) {
                if (const auto* ve = find_vowel(alt)) {
                    add_unique(cands, seen, ve->vowel, telugu_limit);
                }
            }
        }
        for (const auto& kv : lex.ordered_words()) {
            if (cands.size() >= telugu_limit) break;
            if (kv.second.size() > 1 && kv.first.rfind(lower_buf, 0) == 0) {
                add_unique(cands, seen, kv.second, telugu_limit);
            }
        }
    }

    // Single bare consonant
    if (tokens.size() == 1 && tokens[0].kind == Token::Kind::Consonant) {
        const std::string& con_tok = tokens[0].text;
        if (const auto* ce = find_consonant(con_tok)) {
            add_unique(cands, seen, ce->val, telugu_limit);
        }
        auto it = c_alts.find(con_tok);
        if (it != c_alts.end()) {
            for (const auto& alt : it->second) {
                if (const auto* ce = find_consonant(alt)) {
                    add_unique(cands, seen, ce->val, telugu_limit);
                }
            }
            for (const auto& alt : it->second) {
                if (const auto* ce = find_consonant(alt)) {
                    std::u16string with_virama = ce->val;
                    with_virama.push_back(VIRAMA);
                    add_unique(cands, seen, with_virama, telugu_limit);
                }
            }
        }
        if (con_tok == "n" || con_tok == "m") {
            add_unique(cands, seen, std::u16string(1, ANUSVARA), telugu_limit);
        }
    }

    // Trailing nasal n/m
    if (tokens.size() > 1 && tokens.back().kind == Token::Kind::Consonant &&
        (tokens.back().text == "n" || tokens.back().text == "m")) {
        std::string prefix;
        for (size_t i = 0; i + 1 < tokens.size(); ++i) prefix += tokens[i].text;
        add_unique(cands, seen, transliterate_tanglish(prefix + "M", true), telugu_limit);
        add_unique(cands, seen, transliterate_tanglish(raw_buffer, false), telugu_limit);
    }

    // Vowel indices
    std::vector<size_t> vow_indices;
    bool has_aspirate_td = false;
    for (size_t idx = 0; idx < tokens.size(); ++idx) {
        if (tokens[idx].kind == Token::Kind::Vowel && v_alts.find(tokens[idx].text) != v_alts.end()) {
            vow_indices.push_back(idx);
        }
        if (tokens[idx].kind == Token::Kind::Consonant &&
            (tokens[idx].text == "th" || tokens[idx].text == "dh")) {
            has_aspirate_td = true;
        }
    }

    if (has_aspirate_td) {
        std::vector<std::string> deasp;
        deasp.reserve(tokens.size());
        for (const auto& tok : tokens) {
            if (tok.kind == Token::Kind::Consonant && tok.text == "th") deasp.push_back("t");
            else if (tok.kind == Token::Kind::Consonant && tok.text == "dh") deasp.push_back("d");
            else deasp.push_back(tok.text);
        }
        if (!vow_indices.empty()) {
            auto deasp_long = deasp;
            size_t vi0 = vow_indices[0];
            deasp_long[vi0] = v_alts.at(tokens[vi0].text)[0];
            std::string joined;
            for (const auto& p : deasp_long) joined += p;
            add_unique(cands, seen, transliterate_tanglish(joined, true), telugu_limit);
        }
        std::string joined;
        for (const auto& p : deasp) joined += p;
        add_unique(cands, seen, transliterate_tanglish(joined, true), telugu_limit);
    }

    if (tokens.size() == 2 && tokens[0].kind == Token::Kind::Consonant &&
        tokens[1].kind == Token::Kind::Vowel && tokens[1].text != "a" &&
        v_alts.find(tokens[1].text) != v_alts.end()) {
        const std::string& long_v = v_alts.at(tokens[1].text)[0];
        add_unique(cands, seen, transliterate_tanglish(tokens[0].text + long_v, true), telugu_limit);
        if (tokens[0].text == "t" || tokens[0].text == "d") {
            std::string retro = (tokens[0].text == "t") ? "T" : "D";
            add_unique(cands, seen, transliterate_tanglish(retro + tokens[1].text, true), telugu_limit);
            add_unique(cands, seen, transliterate_tanglish(retro + long_v, true), telugu_limit);
        }
    }

    for (size_t idx = 0; idx < tokens.size(); ++idx) {
        if (tokens[idx].kind == Token::Kind::Consonant) {
            auto it = c_alts.find(tokens[idx].text);
            if (it != c_alts.end()) {
                for (const auto& alt : it->second) {
                    std::string swapped;
                    for (size_t j = 0; j < tokens.size(); ++j) {
                        swapped += (j == idx) ? alt : tokens[j].text;
                    }
                    add_unique(cands, seen, transliterate_tanglish(swapped, true), telugu_limit);
                }
            }
        }
    }

    for (size_t idx : vow_indices) {
        for (const auto& alt : v_alts.at(tokens[idx].text)) {
            std::string swapped;
            for (size_t j = 0; j < tokens.size(); ++j) {
                swapped += (j == idx) ? alt : tokens[j].text;
            }
            add_unique(cands, seen, transliterate_tanglish(swapped, true), telugu_limit);
        }
    }

    if (vow_indices.size() == 2) {
        std::string combined;
        for (size_t j = 0; j < tokens.size(); ++j) {
            if (j == vow_indices[0] || j == vow_indices[1]) {
                combined += v_alts.at(tokens[j].text)[0];
            } else {
                combined += tokens[j].text;
            }
        }
        add_unique(cands, seen, transliterate_tanglish(combined, true), telugu_limit);
    }

    if (tokens.size() > 1 && tokens.back().kind == Token::Kind::Consonant) {
        add_unique(cands, seen, transliterate_tanglish(raw_buffer + "a", true), telugu_limit);
    }

    if (lower_buf.size() == 2) {
        for (const auto& kv : lex.ordered_words()) {
            if (cands.size() >= telugu_limit) break;
            if (kv.first.rfind(lower_buf, 0) == 0) {
                add_unique(cands, seen, kv.second, telugu_limit);
            }
        }
    }

    if (cands.size() > telugu_limit) cands.resize(telugu_limit);
    cands.push_back(raw_u16);
    return cands;
}

TeluguEngine::TeluguEngine(InputMode initial_mode)
    : mode_(initial_mode),
      last_telugu_mode_(initial_mode != InputMode::English ? initial_mode : InputMode::Tanglish) {}

InputMode TeluguEngine::cycle_mode() {
    reset_buffer();
    if (mode_ == InputMode::Tanglish) mode_ = InputMode::InScript;
    else if (mode_ == InputMode::InScript) mode_ = InputMode::English;
    else mode_ = InputMode::Tanglish;
    if (mode_ != InputMode::English) last_telugu_mode_ = mode_;
    return mode_;
}

InputMode TeluguEngine::toggle_english_skip() {
    reset_buffer();
    if (mode_ == InputMode::English) {
        mode_ = last_telugu_mode_;
    } else {
        last_telugu_mode_ = mode_;
        mode_ = InputMode::English;
    }
    return mode_;
}

InputMode TeluguEngine::set_mode(InputMode m) {
    reset_buffer();
    mode_ = m;
    if (m != InputMode::English) last_telugu_mode_ = m;
    return mode_;
}

void TeluguEngine::reset_buffer() {
    raw_buffer_.clear();
    preedit_telugu_.clear();
    inline_escape_ = false;
    selected_index_ = 0;
}

std::vector<std::u16string> TeluguEngine::get_candidates(int max_results) const {
    if (mode_ != InputMode::Tanglish || raw_buffer_.empty()) return {};
    return telugukey::get_candidates(raw_buffer_, max_results);
}

int TeluguEngine::move_selection(int delta, int max_results) {
    auto cands = get_candidates(max_results);
    if (cands.empty()) {
        selected_index_ = 0;
        return 0;
    }
    int n = static_cast<int>(cands.size());
    selected_index_ = ((selected_index_ + delta) % n + n) % n;
    return selected_index_;
}

KeyResult TeluguEngine::diff_update(const std::u16string& new_telugu) {
    const std::u16string& old = preedit_telugu_;
    size_t cpl = 0;
    const size_t limit = std::min(old.size(), new_telugu.size());
    while (cpl < limit && old[cpl] == new_telugu[cpl]) ++cpl;
    int backspaces = static_cast<int>(old.size() - cpl);
    std::u16string insert_text = new_telugu.substr(cpl);
    preedit_telugu_ = new_telugu;
    return {backspaces, insert_text, new_telugu, mode_, true, {}};
}

KeyResult TeluguEngine::commit_candidate(int index, int max_results) {
    auto cands = get_candidates(max_results);
    if (cands.empty()) {
        reset_buffer();
        return {0, {}, {}, mode_, false, {}};
    }
    int chosen_idx = (index < 0) ? selected_index_ : index;
    if (chosen_idx < 0 || chosen_idx >= static_cast<int>(cands.size())) {
        chosen_idx = 0;
    }
    std::u16string chosen = cands[chosen_idx];
    const std::u16string& old = preedit_telugu_;
    size_t cpl = 0;
    const size_t limit = std::min(old.size(), chosen.size());
    while (cpl < limit && old[cpl] == chosen[cpl]) ++cpl;
    int backspaces = static_cast<int>(old.size() - cpl);
    std::u16string insert_text = chosen.substr(cpl);
    reset_buffer();
    return {backspaces, insert_text, {}, mode_, true, chosen};
}

KeyResult TeluguEngine::process_key(const std::string& token) {
    if (mode_ == InputMode::English) {
        return {0, {}, {}, mode_, false, {}};
    }

    if (token == "BACKSPACE") {
        if (mode_ == InputMode::Tanglish && !raw_buffer_.empty()) {
            raw_buffer_.pop_back();
            selected_index_ = 0;
            if (raw_buffer_.empty()) {
                inline_escape_ = false;
                return diff_update({});
            }
            if (inline_escape_) {
                return diff_update(utf8_to_u16(raw_buffer_.substr(1)));
            }
            return diff_update(transliterate_tanglish(raw_buffer_, true));
        }
        return {0, {}, {}, mode_, false, {}};
    }

    if (token == "SPACE" || token == "ENTER" || token == "TAB") {
        if (mode_ == InputMode::Tanglish && !raw_buffer_.empty() && !inline_escape_) {
            KeyResult res = commit_candidate(selected_index_);
            res.consumed = false;
            return res;
        }
        std::u16string committed = preedit_telugu_;
        reset_buffer();
        return {0, {}, {}, mode_, false, committed};
    }

    if (token == "ESCAPE" || (token.size() == 1 && is_ascii_space(token[0]))) {
        reset_buffer();
        return {0, {}, {}, mode_, false, {}};
    }

    if (token.size() != 1) {
        reset_buffer();
        return {0, {}, {}, mode_, false, {}};
    }

    char ch = token[0];
    if (mode_ == InputMode::InScript) {
        std::u16string mapped = inscript_lookup(ch);
        if (!mapped.empty()) {
            return {0, mapped, mapped, mode_, true, mapped};
        }
        return {0, {}, {}, mode_, false, {}};
    }

    // Tanglish Phonetic Mode
    if (ch == '\\' && raw_buffer_.empty()) {
        raw_buffer_ = "\\";
        inline_escape_ = true;
        selected_index_ = 0;
        return {0, {}, {}, mode_, true, {}};
    }

    if (inline_escape_) {
        if (ch == '\\' && raw_buffer_ == "\\") {
            reset_buffer();
            return {0, u"\\", {}, mode_, true, u"\\"};
        }
        if (is_ascii_alnum(ch) || ch == '_' || ch == '-' || ch == '.') {
            raw_buffer_.push_back(ch);
            return diff_update(utf8_to_u16(raw_buffer_.substr(1)));
        }
        std::u16string committed = preedit_telugu_;
        reset_buffer();
        return {0, {}, {}, mode_, false, committed};
    }

    if (!raw_buffer_.empty() && ch >= '1' && ch <= '9') {
        auto cands = get_candidates();
        int idx = ch - '1';
        if (idx < static_cast<int>(cands.size())) {
            return commit_candidate(idx);
        }
        std::u16string committed = preedit_telugu_;
        reset_buffer();
        return {0, {}, {}, mode_, false, committed};
    }

    if (raw_buffer_.empty() && is_ascii_digit(ch)) {
        return {0, {}, {}, mode_, false, {}};
    }

    if (is_ascii_alnum(ch) || ch == '~' || ch == '@') {
        raw_buffer_.push_back(ch);
        selected_index_ = 0;
        return diff_update(transliterate_tanglish(raw_buffer_, true));
    }

    if (!raw_buffer_.empty()) {
        KeyResult res = commit_candidate(selected_index_);
        res.consumed = false;
        return res;
    }
    reset_buffer();
    return {0, {}, {}, mode_, false, {}};
}

}  // namespace telugukey
