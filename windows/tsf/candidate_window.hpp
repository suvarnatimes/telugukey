#pragma once

#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>

#include <functional>
#include <string>
#include <vector>

namespace telugukey {

class CandidateWindow {
public:
    using PickCallback = std::function<void(int index)>;

    CandidateWindow() = default;
    ~CandidateWindow();

    void set_instance(HINSTANCE hInst) { hinst_ = hInst; }
    void set_pick_callback(PickCallback cb) { on_pick_ = std::move(cb); }

    void show_candidates(const std::wstring& raw_buffer,
                         const std::vector<std::wstring>& candidates,
                         int selected_index,
                         const POINT& anchor_pt,
                         int caret_height);

    void show_mode_toast(const std::wstring& mode_label);
    void hide();
    bool is_visible() const { return visible_ && hwnd_ && IsWindowVisible(hwnd_); }

private:
    static LRESULT CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam);
    LRESULT handle_message(UINT msg, WPARAM wParam, LPARAM lParam);
    bool ensure_created();
    void paint(HDC hdc);
    HFONT make_font(int pt_size, bool bold, const wchar_t* face) const;

    HINSTANCE hinst_ = nullptr;
    HWND hwnd_ = nullptr;
    PickCallback on_pick_;

    bool visible_ = false;
    bool toast_mode_ = false;
    std::wstring raw_buffer_;
    std::vector<std::wstring> candidates_;
    int selected_index_ = 0;
    std::wstring toast_text_;
    std::vector<RECT> pill_rects_;
    int dpi_ = 96;
};

}  // namespace telugukey
