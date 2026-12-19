#pragma once

#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace telugukey {

enum class InputMode {
    Tanglish = 0,
    InScript = 1,
    English = 2,
};

struct KeyResult {
    int backspaces = 0;
    std::u16string insert_text;
    std::u16string preedit_text;
    InputMode mode = InputMode::Tanglish;
    bool consumed = true;
    std::u16string committed_text;
};

struct Token {
    enum class Kind { Consonant, Vowel, Modifier, Raw };
    Kind kind;
    std::string text;
};

std::u16string utf8_to_u16(const std::string& s);
std::string u16_to_utf8(const std::u16string& s);

std::u16string transliterate_tanglish(const std::string& text, bool auto_sunna = true);
std::u16string inscript_lookup(char ch);
std::string fuzzy_tanglish_key(const std::string& word);
std::vector<Token> tokenize_tanglish(const std::string& text);

class Lexicon {
public:
    static Lexicon& instance();
    void load_file(const std::string& utf8_path);
    bool is_loaded() const { return loaded_; }

    const std::unordered_map<std::string, std::u16string>& exact_words() const { return exact_words_; }
    const std::vector<std::pair<std::string, std::u16string>>& ordered_words() const { return ordered_words_; }
    const std::unordered_map<std::string, std::vector<std::u16string>>& fuzzy_words() const { return fuzzy_words_; }
    const std::unordered_map<std::string, std::vector<std::u16string>>& lex_exact() const { return lex_exact_; }
    const std::unordered_map<std::string, std::vector<std::u16string>>& lex_prefix() const { return lex_prefix_; }

private:
    Lexicon() = default;
    bool loaded_ = false;
    std::vector<std::pair<std::string, std::u16string>> ordered_words_;
    std::unordered_map<std::string, std::u16string> exact_words_;
    std::unordered_map<std::string, std::vector<std::u16string>> fuzzy_words_;
    std::unordered_map<std::string, std::vector<std::u16string>> lex_exact_;
    std::unordered_map<std::string, std::vector<std::u16string>> lex_prefix_;
};

std::vector<std::u16string> get_candidates(const std::string& raw_buffer, int max_results = 6);

class TeluguEngine {
public:
    explicit TeluguEngine(InputMode initial_mode = InputMode::Tanglish);

    InputMode mode() const { return mode_; }
    const std::string& raw_buffer() const { return raw_buffer_; }
    const std::u16string& preedit_telugu() const { return preedit_telugu_; }
    bool inline_escape() const { return inline_escape_; }
    int selected_index() const { return selected_index_; }

    InputMode cycle_mode();
    InputMode toggle_english_skip();
    InputMode set_mode(InputMode m);
    void reset_buffer();

    std::vector<std::u16string> get_candidates(int max_results = 6) const;
    int move_selection(int delta, int max_results = 6);
    KeyResult commit_candidate(int index = -1, int max_results = 6);
    KeyResult process_key(const std::string& token);

private:
    KeyResult diff_update(const std::u16string& new_telugu);

    InputMode mode_ = InputMode::Tanglish;
    InputMode last_telugu_mode_ = InputMode::Tanglish;
    std::string raw_buffer_;
    std::u16string preedit_telugu_;
    bool inline_escape_ = false;
    int selected_index_ = 0;
};

}  // namespace telugukey
