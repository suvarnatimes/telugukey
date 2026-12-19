#include "candidate_window.hpp"

#include <algorithm>
#include <windowsx.h>

namespace telugukey {

namespace {

constexpr wchar_t kClassName[] = L"TeluguKeyTSFCandidateWnd";
constexpr UINT_PTR kToastTimerId = 101;

constexpr COLORREF kBg = RGB(15, 23, 42);        // #0F172A
constexpr COLORREF kBorder = RGB(56, 189, 248);  // #38BDF8
constexpr COLORREF kTopBg = RGB(22, 32, 50);     // #162032
constexpr COLORREF kChipBg = RGB(30, 41, 59);    // #1E293B
constexpr COLORREF kActiveBg = RGB(37, 99, 235); // #2563EB
constexpr COLORREF kFg = RGB(248, 250, 252);     // #F8FAFC
constexpr COLORREF kMuted = RGB(148, 163, 184);  // #94A3B8

inline int scale_px(int px, int dpi) {
    return MulDiv(px, dpi, 96);
}

void fill_solid(HDC hdc, const RECT& rc, COLORREF color) {
    HBRUSH br = CreateSolidBrush(color);
    FillRect(hdc, &rc, br);
    DeleteObject(br);
}

void draw_round_rect(HDC hdc, const RECT& rc, int radius, COLORREF fill, COLORREF stroke) {
    HBRUSH br = CreateSolidBrush(fill);
    HPEN pen = CreatePen(PS_SOLID, 1, stroke);
    HGDIOBJ oldBr = SelectObject(hdc, br);
    HGDIOBJ oldPen = SelectObject(hdc, pen);
    RoundRect(hdc, rc.left, rc.top, rc.right, rc.bottom, radius, radius);
    SelectObject(hdc, oldBr);
    SelectObject(hdc, oldPen);
    DeleteObject(br);
    DeleteObject(pen);
}

}  // namespace

CandidateWindow::~CandidateWindow() {
    if (hwnd_ && IsWindow(hwnd_)) {
        DestroyWindow(hwnd_);
        hwnd_ = nullptr;
    }
}

HFONT CandidateWindow::make_font(int pt_size, bool bold, const wchar_t* face) const {
    int height = -MulDiv(pt_size, dpi_, 72);
    return CreateFontW(height, 0, 0, 0, bold ? FW_BOLD : FW_NORMAL, FALSE, FALSE, FALSE,
                       DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                       CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, face);
}

bool CandidateWindow::ensure_created() {
    if (hwnd_ && IsWindow(hwnd_)) return true;

    WNDCLASSEXW wc{};
    wc.cbSize = sizeof(wc);
    wc.style = CS_HREDRAW | CS_VREDRAW;
    wc.lpfnWndProc = CandidateWindow::WndProc;
    wc.hInstance = hinst_ ? hinst_ : GetModuleHandleW(nullptr);
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    wc.lpszClassName = kClassName;
    RegisterClassExW(&wc);

    hwnd_ = CreateWindowExW(
        WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST,
        kClassName,
        L"",
        WS_POPUP,
        0, 0, 100, 48,
        nullptr,
        nullptr,
        wc.hInstance,
        this);
    if (!hwnd_) return false;

    HDC screenDC = GetDC(hwnd_);
    if (screenDC) {
        dpi_ = GetDeviceCaps(screenDC, LOGPIXELSX);
        if (dpi_ <= 0) dpi_ = 96;
        ReleaseDC(hwnd_, screenDC);
    }
    return true;
}

void CandidateWindow::show_candidates(const std::wstring& raw_buffer,
                                      const std::vector<std::wstring>& candidates,
                                      int selected_index,
                                      const POINT& anchor_pt,
                                      int caret_height) {
    if (raw_buffer.empty() || candidates.empty()) {
        hide();
        return;
    }
    if (!ensure_created()) return;

    KillTimer(hwnd_, kToastTimerId);
    toast_mode_ = false;
    raw_buffer_ = raw_buffer;
    candidates_ = candidates;
    selected_index_ = selected_index;
    pill_rects_.clear();

    HDC hdc = GetDC(hwnd_);
    HFONT fSmall = make_font(9, false, L"Segoe UI");
    HFONT fRaw = make_font(10, true, L"Consolas");
    HFONT fCand = make_font(11, false, L"Nirmala UI");
    HFONT fCandBold = make_font(11, true, L"Nirmala UI");

    int padX = scale_px(10, dpi_);
    int topH = scale_px(28, dpi_);
    int stripH = scale_px(38, dpi_);
    int gap = scale_px(6, dpi_);
    int pillPadX = scale_px(10, dpi_);

    HGDIOBJ oldFont = SelectObject(hdc, fSmall);
    SIZE szLabel{};
    GetTextExtentPoint32W(hdc, L"Pre-edit:", 9, &szLabel);
    SIZE szHint{};
    GetTextExtentPoint32W(hdc, L"1-9 / Click / Space", 19, &szHint);

    SelectObject(hdc, fRaw);
    SIZE szRaw{};
    GetTextExtentPoint32W(hdc, raw_buffer_.c_str(), static_cast<int>(raw_buffer_.size()), &szRaw);

    int headerW = padX + szLabel.cx + scale_px(6, dpi_) + szRaw.cx + scale_px(16, dpi_) + szHint.cx + padX;

    int xCursor = padX;
    int pillTop = topH + scale_px(5, dpi_);
    int pillBottom = topH + stripH - scale_px(5, dpi_);

    for (size_t i = 0; i < candidates_.size(); ++i) {
        std::wstring label = std::to_wstring(i + 1) + L". " + candidates_[i];
        SelectObject(hdc, (static_cast<int>(i) == selected_index_) ? fCandBold : fCand);
        SIZE sz{};
        GetTextExtentPoint32W(hdc, label.c_str(), static_cast<int>(label.size()), &sz);
        int pw = sz.cx + pillPadX * 2;
        RECT rc{xCursor, pillTop, xCursor + pw, pillBottom};
        pill_rects_.push_back(rc);
        xCursor += pw + gap;
    }

    SelectObject(hdc, oldFont);
    DeleteObject(fSmall);
    DeleteObject(fRaw);
    DeleteObject(fCand);
    DeleteObject(fCandBold);
    ReleaseDC(hwnd_, hdc);

    int stripW = xCursor - gap + padX;
    int totalW = (std::max)(headerW, stripW) + 2;
    int totalH = topH + stripH + 2;

    POINT pt = anchor_pt;
    HMONITOR hMon = MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST);
    MONITORINFO mi{};
    mi.cbSize = sizeof(mi);
    RECT work{0, 0, GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN)};
    if (GetMonitorInfoW(hMon, &mi)) {
        work = mi.rcWork;
    }

    int x = pt.x;
    int y = pt.y + (caret_height > 0 ? caret_height + scale_px(4, dpi_) : scale_px(22, dpi_));
    if (x == 0 && y <= scale_px(26, dpi_)) {
        x = work.right - totalW - scale_px(24, dpi_);
        y = work.bottom - totalH - scale_px(24, dpi_);
    }
    if (y + totalH > work.bottom - 4) {
        int aboveY = pt.y - totalH - scale_px(6, dpi_);
        y = (aboveY >= work.top + 4) ? aboveY : (work.bottom - totalH - 4);
    }
    if (x + totalW > work.right - 4) x = work.right - totalW - 4;
    if (x < work.left + 4) x = work.left + 4;
    if (y < work.top + 4) y = work.top + 4;

    visible_ = true;
    SetWindowPos(hwnd_, HWND_TOPMOST, x, y, totalW, totalH,
                 SWP_NOACTIVATE | SWP_SHOWWINDOW);
    InvalidateRect(hwnd_, nullptr, FALSE);
}

void CandidateWindow::show_mode_toast(const std::wstring& mode_label) {
    if (!ensure_created()) return;

    toast_mode_ = true;
    toast_text_ = mode_label;
    pill_rects_.clear();

    HDC hdc = GetDC(hwnd_);
    HFONT f = make_font(10, true, L"Nirmala UI");
    HGDIOBJ old = SelectObject(hdc, f);
    SIZE sz{};
    GetTextExtentPoint32W(hdc, toast_text_.c_str(), static_cast<int>(toast_text_.size()), &sz);
    SelectObject(hdc, old);
    DeleteObject(f);
    ReleaseDC(hwnd_, hdc);

    int totalW = sz.cx + scale_px(28, dpi_);
    int totalH = scale_px(32, dpi_);

    POINT pt{};
    GetCursorPos(&pt);
    HMONITOR hMon = MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST);
    MONITORINFO mi{};
    mi.cbSize = sizeof(mi);
    RECT work{0, 0, GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN)};
    if (GetMonitorInfoW(hMon, &mi)) work = mi.rcWork;

    int x = work.right - totalW - scale_px(24, dpi_);
    int y = work.bottom - totalH - scale_px(20, dpi_);

    visible_ = true;
    SetWindowPos(hwnd_, HWND_TOPMOST, x, y, totalW, totalH,
                 SWP_NOACTIVATE | SWP_SHOWWINDOW);
    InvalidateRect(hwnd_, nullptr, FALSE);
    SetTimer(hwnd_, kToastTimerId, 1400, nullptr);
}

void CandidateWindow::hide() {
    visible_ = false;
    toast_mode_ = false;
    if (hwnd_ && IsWindow(hwnd_)) {
        KillTimer(hwnd_, kToastTimerId);
        ShowWindow(hwnd_, SW_HIDE);
    }
}

LRESULT CALLBACK CandidateWindow::WndProc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    CandidateWindow* self = nullptr;
    if (msg == WM_NCCREATE) {
        auto* cs = reinterpret_cast<CREATESTRUCTW*>(lParam);
        self = reinterpret_cast<CandidateWindow*>(cs->lpCreateParams);
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(self));
    } else {
        self = reinterpret_cast<CandidateWindow*>(GetWindowLongPtrW(hwnd, GWLP_USERDATA));
    }
    if (self) {
        return self->handle_message(msg, wParam, lParam);
    }
    return DefWindowProcW(hwnd, msg, wParam, lParam);
}

LRESULT CandidateWindow::handle_message(UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
    case WM_MOUSEACTIVATE:
        return MA_NOACTIVATE;

    case WM_TIMER:
        if (wParam == kToastTimerId) {
            hide();
            return 0;
        }
        break;

    case WM_LBUTTONUP: {
        if (!toast_mode_ && on_pick_) {
            POINT pt{GET_X_LPARAM(lParam), GET_Y_LPARAM(lParam)};
            for (size_t i = 0; i < pill_rects_.size(); ++i) {
                if (PtInRect(&pill_rects_[i], pt)) {
                    on_pick_(static_cast<int>(i));
                    break;
                }
            }
        }
        return 0;
    }

    case WM_PAINT: {
        PAINTSTRUCT ps{};
        HDC hdc = BeginPaint(hwnd_, &ps);
        paint(hdc);
        EndPaint(hwnd_, &ps);
        return 0;
    }
    }
    return DefWindowProcW(hwnd_, msg, wParam, lParam);
}

void CandidateWindow::paint(HDC hdc) {
    RECT client{};
    GetClientRect(hwnd_, &client);
    int w = client.right - client.left;
    int h = client.bottom - client.top;
    if (w <= 0 || h <= 0) return;

    HDC mem = CreateCompatibleDC(hdc);
    HBITMAP bmp = CreateCompatibleBitmap(hdc, w, h);
    HGDIOBJ oldBmp = SelectObject(mem, bmp);

    SetBkMode(mem, TRANSPARENT);
    fill_solid(mem, client, kBorder);

    RECT inner{1, 1, w - 1, h - 1};
    fill_solid(mem, inner, kBg);

    if (toast_mode_) {
        HFONT f = make_font(10, true, L"Nirmala UI");
        HGDIOBJ oldF = SelectObject(mem, f);
        SetTextColor(mem, kFg);
        DrawTextW(mem, toast_text_.c_str(), -1, &inner,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
        SelectObject(mem, oldF);
        DeleteObject(f);
    } else {
        int topH = scale_px(28, dpi_);
        RECT topRect{1, 1, w - 1, topH};
        fill_solid(mem, topRect, kTopBg);

        int padX = scale_px(10, dpi_);
        HFONT fSmall = make_font(9, false, L"Segoe UI");
        HFONT fRaw = make_font(10, true, L"Consolas");
        HFONT fCand = make_font(11, false, L"Nirmala UI");
        HFONT fCandBold = make_font(11, true, L"Nirmala UI");

        HGDIOBJ oldF = SelectObject(mem, fSmall);
        SetTextColor(mem, kMuted);
        SIZE szLbl{};
        GetTextExtentPoint32W(mem, L"Pre-edit:", 9, &szLbl);
        RECT rcLbl{padX, 1, padX + szLbl.cx + 4, topH};
        DrawTextW(mem, L"Pre-edit:", -1, &rcLbl, DT_LEFT | DT_VCENTER | DT_SINGLELINE);

        SelectObject(mem, fRaw);
        SetTextColor(mem, kBorder);
        RECT rcRaw{padX + szLbl.cx + scale_px(6, dpi_), 1, w - padX, topH};
        DrawTextW(mem, raw_buffer_.c_str(), -1, &rcRaw,
                  DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);

        SelectObject(mem, fSmall);
        SetTextColor(mem, kMuted);
        RECT rcHint{padX, 1, w - padX, topH};
        DrawTextW(mem, L"1-9 / Click / Space", -1, &rcHint,
                  DT_RIGHT | DT_VCENTER | DT_SINGLELINE);

        for (size_t i = 0; i < candidates_.size() && i < pill_rects_.size(); ++i) {
            bool isActive = (static_cast<int>(i) == selected_index_);
            bool isLastRaw = (i + 1 == candidates_.size() && candidates_[i] == raw_buffer_);
            COLORREF bg = isActive ? kActiveBg : kChipBg;
            COLORREF fg = isActive ? RGB(255, 255, 255) : (isLastRaw ? kMuted : kFg);
            COLORREF stroke = isActive ? kBorder : kChipBg;
            draw_round_rect(mem, pill_rects_[i], scale_px(6, dpi_), bg, stroke);

            SelectObject(mem, isActive ? fCandBold : fCand);
            SetTextColor(mem, fg);
            std::wstring txt = std::to_wstring(i + 1) + L". " + candidates_[i];
            RECT r = pill_rects_[i];
            DrawTextW(mem, txt.c_str(), -1, &r,
                      DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
        }

        SelectObject(mem, oldF);
        DeleteObject(fSmall);
        DeleteObject(fRaw);
        DeleteObject(fCand);
        DeleteObject(fCandBold);
    }

    BitBlt(hdc, 0, 0, w, h, mem, 0, 0, SRCCOPY);
    SelectObject(mem, oldBmp);
    DeleteObject(bmp);
    DeleteDC(mem);
}

}  // namespace telugukey
