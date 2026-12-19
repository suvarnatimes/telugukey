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
#include <msctf.h>
#include <ctfutb.h>
#include <olectl.h>

#include <cstring>
#include <memory>
#include <string>
#include <vector>

#include "candidate_window.hpp"
#include "telugu_core.hpp"

namespace {

// {A47D9E21-6C8B-4B4E-9F1A-3E7C8D50B110}
constexpr GUID CLSID_TeluguKeyTSF = {
    0xa47d9e21, 0x6c8b, 0x4b4e, {0x9f, 0x1a, 0x3e, 0x7c, 0x8d, 0x50, 0xb1, 0x10}};

// {B82F4C19-3A7E-4D92-8E11-5C6A9F20D220}
constexpr GUID GUID_TeluguKeyProfile = {
    0xb82f4c19, 0x3a7e, 0x4d92, {0x8e, 0x11, 0x5c, 0x6a, 0x9f, 0x20, 0xd2, 0x20}};

// {C19E7A33-2B5D-4F18-9A44-7D8B1E30E330}
constexpr GUID GUID_TeluguKeyDisplayAttr = {
    0xc19e7a33, 0x2b5d, 0x4f18, {0x9a, 0x44, 0x7d, 0x8b, 0x1e, 0x30, 0xe3, 0x30}};

// {D28F6B44-1C9A-4E27-8B55-9A1C2D40F440}
constexpr GUID GUID_TeluguKeyLangBarMode = {
    0xd28f6b44, 0x1c9a, 0x4e27, {0x8b, 0x55, 0x9a, 0x1c, 0x2d, 0x40, 0xf4, 0x40}};

// Capability & category GUIDs (explicitly defined to avoid Windows SDK version differences)
constexpr GUID kCatTipKeyboard = {
    0x34745c63, 0xb2f0, 0x4784, {0x8b, 0x67, 0x5e, 0x12, 0xc8, 0x70, 0x1a, 0x31}};
constexpr GUID kCatCategoryOfTip = {
    0x534c48c1, 0x0607, 0x4098, {0xa5, 0x21, 0x4f, 0xc8, 0x99, 0xc7, 0x3e, 0x90}};
constexpr GUID kCatDisplayAttrProvider = {
    0x046b8c80, 0x1647, 0x40f7, {0x9b, 0x21, 0xb9, 0x3b, 0x81, 0xaa, 0xbc, 0x1b}};
constexpr GUID kCatSecureMode = {
    0x49d2f9ce, 0x1f5e, 0x11d7, {0xa6, 0xd3, 0x00, 0x06, 0x5b, 0x84, 0x43, 0x5c}};
constexpr GUID kCatUIElementEnabled = {
    0x49d2f9cf, 0x1f5e, 0x11d7, {0xa6, 0xd3, 0x00, 0x06, 0x5b, 0x84, 0x43, 0x5c}};
constexpr GUID kCatInputModeComp = {
    0xccf05dd7, 0x4a87, 0x11d7, {0xa6, 0xe2, 0x00, 0x06, 0x5b, 0x84, 0x43, 0x5c}};
constexpr GUID kCatComless = {
    0x34745c10, 0xab0f, 0x4fc5, {0xa8, 0xeb, 0xe4, 0x97, 0x67, 0xc7, 0xc4, 0x43}};
constexpr GUID kCatImmersiveSupport = {
    0x13a016df, 0x560b, 0x46cd, {0x94, 0x7a, 0x4c, 0x3a, 0xf1, 0xe0, 0xe3, 0x5d}};
constexpr GUID kCatSystraySupport = {
    0x25504fb4, 0x7bab, 0x4bc1, {0x9c, 0x69, 0xcf, 0x81, 0x89, 0x0f, 0x0e, 0xf5}};

constexpr LANGID kTeluguLangId = 0x044A;
constexpr wchar_t kServiceName[] = L"Telugu Dual Keyboard";
constexpr wchar_t kClsidStr[] = L"{A47D9E21-6C8B-4B4E-9F1A-3E7C8D50B110}";
constexpr wchar_t kProfileTipStr[] =
    L"0x044a:{A47D9E21-6C8B-4B4E-9F1A-3E7C8D50B110}{B82F4C19-3A7E-4D92-8E11-5C6A9F20D220}";
constexpr int kIdAppIcon = 100;

HINSTANCE g_hInst = nullptr;
LONG g_dllRefCount = 0;

void DllAddRef() { InterlockedIncrement(&g_dllRefCount); }
void DllRelease() { InterlockedDecrement(&g_dllRefCount); }

std::wstring to_wstring(const std::u16string& u16) {
    return std::wstring(reinterpret_cast<const wchar_t*>(u16.data()), u16.size());
}

std::wstring get_module_dir() {
    wchar_t path[MAX_PATH]{};
    GetModuleFileNameW(g_hInst, path, MAX_PATH);
    std::wstring s(path);
    size_t slash = s.find_last_of(L"\\/");
    return (slash != std::wstring::npos) ? s.substr(0, slash) : L".";
}

void ensure_lexicon_loaded() {
    auto& lex = telugukey::Lexicon::instance();
    if (lex.is_loaded()) return;
    std::wstring dir = get_module_dir();
    std::wstring dictW = dir + L"\\telugu_tsf_dict.tsv";
    int needed = WideCharToMultiByte(CP_UTF8, 0, dictW.c_str(), -1, nullptr, 0, nullptr, nullptr);
    if (needed > 1) {
        std::string utf8(static_cast<size_t>(needed - 1), '\0');
        WideCharToMultiByte(CP_UTF8, 0, dictW.c_str(), -1, &utf8[0], needed, nullptr, nullptr);
        lex.load_file(utf8);
    }
}

char translate_vk_to_ascii(WPARAM vk, LPARAM lParam, BOOL shiftDown) {
    BYTE state[256]{};
    if (shiftDown) {
        state[VK_SHIFT] = 0x80;
        state[VK_LSHIFT] = 0x80;
    }
    UINT scan = static_cast<UINT>((lParam >> 16) & 0xFF);
    wchar_t buf[8]{};
    int rc = ToUnicode(static_cast<UINT>(vk), scan, state, buf, 8, 0x4);
    if (rc == 0) {
        rc = ToUnicode(static_cast<UINT>(vk), scan, state, buf, 8, 0);
    }
    if (rc == 1 && buf[0] >= 0x20 && buf[0] < 0x7F) {
        return static_cast<char>(buf[0]);
    }
    return '\0';
}

// ============================================================================
// Display Attribute Info (dotted underline for live pre-edit composition)
// ============================================================================
class TeluguDisplayAttributeInfo final : public ITfDisplayAttributeInfo {
public:
    TeluguDisplayAttributeInfo() : ref_(1) { DllAddRef(); }
    ~TeluguDisplayAttributeInfo() { DllRelease(); }

    STDMETHODIMP QueryInterface(REFIID riid, void** ppv) override {
        if (!ppv) return E_INVALIDARG;
        *ppv = nullptr;
        if (IsEqualIID(riid, IID_IUnknown) || IsEqualIID(riid, IID_ITfDisplayAttributeInfo)) {
            *ppv = static_cast<ITfDisplayAttributeInfo*>(this);
            AddRef();
            return S_OK;
        }
        return E_NOINTERFACE;
    }
    STDMETHODIMP_(ULONG) AddRef() override { return InterlockedIncrement(&ref_); }
    STDMETHODIMP_(ULONG) Release() override {
        LONG c = InterlockedDecrement(&ref_);
        if (c == 0) delete this;
        return c;
    }

    STDMETHODIMP GetGUID(GUID* pguid) override {
        if (!pguid) return E_INVALIDARG;
        *pguid = GUID_TeluguKeyDisplayAttr;
        return S_OK;
    }
    STDMETHODIMP GetDescription(BSTR* pbstrDesc) override {
        if (!pbstrDesc) return E_INVALIDARG;
        *pbstrDesc = SysAllocString(L"Telugu Dual Pre-edit Composition");
        return *pbstrDesc ? S_OK : E_OUTOFMEMORY;
    }
    STDMETHODIMP GetAttributeInfo(TF_DISPLAYATTRIBUTE* pda) override {
        if (!pda) return E_INVALIDARG;
        pda->crText.type = TF_CT_NONE;
        pda->crBk.type = TF_CT_NONE;
        pda->lsStyle = TF_LS_DOT;
        pda->fBoldLine = FALSE;
        pda->crLine.type = TF_CT_NONE;
        pda->bAttr = TF_ATTR_INPUT;
        return S_OK;
    }
    STDMETHODIMP SetAttributeInfo(const TF_DISPLAYATTRIBUTE*) override { return E_NOTIMPL; }
    STDMETHODIMP Reset() override { return S_OK; }

private:
    LONG ref_;
};

class TeluguEnumDisplayAttributeInfo final : public IEnumTfDisplayAttributeInfo {
public:
    TeluguEnumDisplayAttributeInfo() : ref_(1), idx_(0) { DllAddRef(); }
    ~TeluguEnumDisplayAttributeInfo() { DllRelease(); }

    STDMETHODIMP QueryInterface(REFIID riid, void** ppv) override {
        if (!ppv) return E_INVALIDARG;
        *ppv = nullptr;
        if (IsEqualIID(riid, IID_IUnknown) || IsEqualIID(riid, IID_IEnumTfDisplayAttributeInfo)) {
            *ppv = static_cast<IEnumTfDisplayAttributeInfo*>(this);
            AddRef();
            return S_OK;
        }
        return E_NOINTERFACE;
    }
    STDMETHODIMP_(ULONG) AddRef() override { return InterlockedIncrement(&ref_); }
    STDMETHODIMP_(ULONG) Release() override {
        LONG c = InterlockedDecrement(&ref_);
        if (c == 0) delete this;
        return c;
    }

    STDMETHODIMP Clone(IEnumTfDisplayAttributeInfo** ppEnum) override {
        if (!ppEnum) return E_INVALIDARG;
        auto* e = new TeluguEnumDisplayAttributeInfo();
        e->idx_ = idx_;
        *ppEnum = e;
        return S_OK;
    }
    STDMETHODIMP Next(ULONG ulCount, ITfDisplayAttributeInfo** rgInfo, ULONG* pcFetched) override {
        ULONG fetched = 0;
        while (fetched < ulCount && idx_ == 0) {
            rgInfo[fetched] = new TeluguDisplayAttributeInfo();
            ++fetched;
            ++idx_;
        }
        if (pcFetched) *pcFetched = fetched;
        return (fetched == ulCount) ? S_OK : S_FALSE;
    }
    STDMETHODIMP Reset() override {
        idx_ = 0;
        return S_OK;
    }
    STDMETHODIMP Skip(ULONG ulCount) override {
        if (ulCount > 0 && idx_ == 0) {
            idx_ = 1;
            --ulCount;
        }
        return (ulCount == 0) ? S_OK : S_FALSE;
    }

private:
    LONG ref_;
    ULONG idx_;
};

// ============================================================================
// Main TSF Text Input Processor
// ============================================================================
class TeluguTSFService final : public ITfTextInputProcessorEx,
                              public ITfThreadMgrEventSink,
                              public ITfKeyEventSink,
                              public ITfCompositionSink,
                              public ITfDisplayAttributeProvider,
                              public ITfLangBarItemButton,
                              public ITfSource {
public:
    TeluguTSFService();
    ~TeluguTSFService();

    // IUnknown
    STDMETHODIMP QueryInterface(REFIID riid, void** ppv) override;
    STDMETHODIMP_(ULONG) AddRef() override;
    STDMETHODIMP_(ULONG) Release() override;

    // ITfTextInputProcessor / Ex
    STDMETHODIMP Activate(ITfThreadMgr* ptim, TfClientId tid) override;
    STDMETHODIMP Deactivate() override;
    STDMETHODIMP ActivateEx(ITfThreadMgr* ptim, TfClientId tid, DWORD dwFlags) override;

    // ITfThreadMgrEventSink
    STDMETHODIMP OnInitDocumentMgr(ITfDocumentMgr*) override { return S_OK; }
    STDMETHODIMP OnUninitDocumentMgr(ITfDocumentMgr*) override { return S_OK; }
    STDMETHODIMP OnSetFocus(ITfDocumentMgr* pDocMgrFocus, ITfDocumentMgr* pDocMgrPrevFocus) override;
    STDMETHODIMP OnPushContext(ITfContext*) override { return S_OK; }
    STDMETHODIMP OnPopContext(ITfContext*) override { return S_OK; }

    // ITfKeyEventSink
    STDMETHODIMP OnSetFocus(BOOL fForeground) override;
    STDMETHODIMP OnTestKeyDown(ITfContext* pic, WPARAM wParam, LPARAM lParam, BOOL* pfEaten) override;
    STDMETHODIMP OnKeyDown(ITfContext* pic, WPARAM wParam, LPARAM lParam, BOOL* pfEaten) override;
    STDMETHODIMP OnTestKeyUp(ITfContext*, WPARAM, LPARAM, BOOL* pfEaten) override {
        if (pfEaten) *pfEaten = FALSE;
        return S_OK;
    }
    STDMETHODIMP OnKeyUp(ITfContext*, WPARAM, LPARAM, BOOL* pfEaten) override {
        if (pfEaten) *pfEaten = FALSE;
        return S_OK;
    }
    STDMETHODIMP OnPreservedKey(ITfContext*, REFGUID, BOOL* pfEaten) override {
        if (pfEaten) *pfEaten = FALSE;
        return S_OK;
    }

    // ITfCompositionSink
    STDMETHODIMP OnCompositionTerminated(TfEditCookie ecWrite, ITfComposition* pComposition) override;

    // ITfDisplayAttributeProvider
    STDMETHODIMP EnumDisplayAttributeInfo(IEnumTfDisplayAttributeInfo** ppEnum) override;
    STDMETHODIMP GetDisplayAttributeInfo(REFGUID guid, ITfDisplayAttributeInfo** ppInfo) override;

    // ITfLangBarItem / ITfLangBarItemButton
    STDMETHODIMP GetInfo(TF_LANGBARITEMINFO* pInfo) override;
    STDMETHODIMP GetStatus(DWORD* pdwStatus) override;
    STDMETHODIMP Show(BOOL fShow) override;
    STDMETHODIMP GetTooltipString(BSTR* pbstrToolTip) override;
    STDMETHODIMP OnClick(TfLBIClick click, POINT pt, const RECT* prcArea) override;
    STDMETHODIMP InitMenu(ITfMenu* pMenu) override;
    STDMETHODIMP OnMenuSelect(UINT wID) override;
    STDMETHODIMP GetIcon(HICON* phIcon) override;
    STDMETHODIMP GetText(BSTR* pbstrText) override;

    // ITfSource
    STDMETHODIMP AdviseSink(REFIID riid, IUnknown* punk, DWORD* pdwCookie) override;
    STDMETHODIMP UnadviseSink(DWORD dwCookie) override;

    // Internal EditSession workers
    HRESULT do_update_composition(TfEditCookie ec, ITfContext* pic, const std::wstring& text, bool show_popup);
    HRESULT do_commit_text(TfEditCookie ec, ITfContext* pic, const std::wstring& text);
    HRESULT do_insert_direct(TfEditCookie ec, ITfContext* pic, const std::wstring& text);

private:
    enum class EditOp { UpdateComposition, CommitText, InsertDirect };

    class EditSession final : public ITfEditSession {
    public:
        EditSession(TeluguTSFService* svc, ITfContext* pic, EditOp op, std::wstring text, bool show_popup)
            : ref_(1), svc_(svc), pic_(pic), op_(op), text_(std::move(text)), show_popup_(show_popup) {
            svc_->AddRef();
            if (pic_) pic_->AddRef();
        }
        ~EditSession() {
            if (pic_) pic_->Release();
            svc_->Release();
        }
        STDMETHODIMP QueryInterface(REFIID riid, void** ppv) override {
            if (!ppv) return E_INVALIDARG;
            *ppv = nullptr;
            if (IsEqualIID(riid, IID_IUnknown) || IsEqualIID(riid, IID_ITfEditSession)) {
                *ppv = static_cast<ITfEditSession*>(this);
                AddRef();
                return S_OK;
            }
            return E_NOINTERFACE;
        }
        STDMETHODIMP_(ULONG) AddRef() override { return InterlockedIncrement(&ref_); }
        STDMETHODIMP_(ULONG) Release() override {
            LONG c = InterlockedDecrement(&ref_);
            if (c == 0) delete this;
            return c;
        }
        STDMETHODIMP DoEditSession(TfEditCookie ec) override {
            switch (op_) {
            case EditOp::UpdateComposition:
                return svc_->do_update_composition(ec, pic_, text_, show_popup_);
            case EditOp::CommitText:
                return svc_->do_commit_text(ec, pic_, text_);
            case EditOp::InsertDirect:
                return svc_->do_insert_direct(ec, pic_, text_);
            }
            return E_FAIL;
        }

    private:
        LONG ref_;
        TeluguTSFService* svc_;
        ITfContext* pic_;
        EditOp op_;
        std::wstring text_;
        bool show_popup_;
    };

    void run_sync_edit(ITfContext* pic, EditOp op, const std::wstring& text, bool show_popup = false);
    void run_async_edit(ITfContext* pic, EditOp op, const std::wstring& text);
    void commit_active_sync(ITfContext* pic, const std::wstring& suffix = L"");
    void commit_candidate_async(int index);
    void refresh_popup_at_caret(TfEditCookie ec, ITfContext* pic, ITfRange* pRange);
    void set_display_attr(TfEditCookie ec, ITfContext* pic, ITfRange* pRange);
    void clear_display_attr(TfEditCookie ec, ITfContext* pic, ITfRange* pRange);
    void notify_langbar_update();
    std::wstring current_mode_toast() const;

    LONG ref_;
    ITfThreadMgr* thread_mgr_ = nullptr;
    TfClientId client_id_ = TF_CLIENTID_NULL;
    DWORD thread_mgr_cookie_ = TF_INVALID_COOKIE;
    TfGuidAtom display_attr_atom_ = TF_INVALID_GUIDATOM;

    ITfComposition* composition_ = nullptr;
    ITfContext* active_ctx_ = nullptr;
    ITfLangBarItemSink* langbar_sink_ = nullptr;
    DWORD langbar_cookie_ = 1;
    POINT last_anchor_{0, 0};
    int last_caret_h_ = 20;

    telugukey::TeluguEngine engine_{telugukey::InputMode::Tanglish};
    telugukey::CandidateWindow popup_;
};

TeluguTSFService::TeluguTSFService() : ref_(1) {
    DllAddRef();
    popup_.set_instance(g_hInst);
    popup_.set_pick_callback([this](int index) { commit_candidate_async(index); });
}

TeluguTSFService::~TeluguTSFService() {
    Deactivate();
    DllRelease();
}

STDMETHODIMP TeluguTSFService::QueryInterface(REFIID riid, void** ppv) {
    if (!ppv) return E_INVALIDARG;
    *ppv = nullptr;
    if (IsEqualIID(riid, IID_IUnknown) || IsEqualIID(riid, IID_ITfTextInputProcessor) ||
        IsEqualIID(riid, IID_ITfTextInputProcessorEx)) {
        *ppv = static_cast<ITfTextInputProcessorEx*>(this);
    } else if (IsEqualIID(riid, IID_ITfThreadMgrEventSink)) {
        *ppv = static_cast<ITfThreadMgrEventSink*>(this);
    } else if (IsEqualIID(riid, IID_ITfKeyEventSink)) {
        *ppv = static_cast<ITfKeyEventSink*>(this);
    } else if (IsEqualIID(riid, IID_ITfCompositionSink)) {
        *ppv = static_cast<ITfCompositionSink*>(this);
    } else if (IsEqualIID(riid, IID_ITfDisplayAttributeProvider)) {
        *ppv = static_cast<ITfDisplayAttributeProvider*>(this);
    } else if (IsEqualIID(riid, IID_ITfLangBarItem) || IsEqualIID(riid, IID_ITfLangBarItemButton)) {
        *ppv = static_cast<ITfLangBarItemButton*>(this);
    } else if (IsEqualIID(riid, IID_ITfSource)) {
        *ppv = static_cast<ITfSource*>(this);
    } else {
        return E_NOINTERFACE;
    }
    AddRef();
    return S_OK;
}

STDMETHODIMP_(ULONG) TeluguTSFService::AddRef() { return InterlockedIncrement(&ref_); }
STDMETHODIMP_(ULONG) TeluguTSFService::Release() {
    LONG c = InterlockedDecrement(&ref_);
    if (c == 0) delete this;
    return c;
}

STDMETHODIMP TeluguTSFService::Activate(ITfThreadMgr* ptim, TfClientId tid) {
    return ActivateEx(ptim, tid, 0);
}

STDMETHODIMP TeluguTSFService::ActivateEx(ITfThreadMgr* ptim, TfClientId tid, DWORD) {
    if (!ptim) return E_INVALIDARG;
    Deactivate();

    thread_mgr_ = ptim;
    thread_mgr_->AddRef();
    client_id_ = tid;

    ITfSource* pSource = nullptr;
    if (SUCCEEDED(thread_mgr_->QueryInterface(IID_ITfSource, reinterpret_cast<void**>(&pSource)))) {
        pSource->AdviseSink(IID_ITfThreadMgrEventSink, static_cast<ITfThreadMgrEventSink*>(this), &thread_mgr_cookie_);
        pSource->Release();
    }

    ITfKeystrokeMgr* pKeystrokeMgr = nullptr;
    if (SUCCEEDED(thread_mgr_->QueryInterface(IID_ITfKeystrokeMgr, reinterpret_cast<void**>(&pKeystrokeMgr)))) {
        pKeystrokeMgr->AdviseKeyEventSink(client_id_, static_cast<ITfKeyEventSink*>(this), TRUE);
        pKeystrokeMgr->Release();
    }

    ITfCategoryMgr* pCatMgr = nullptr;
    if (SUCCEEDED(CoCreateInstance(CLSID_TF_CategoryMgr, nullptr, CLSCTX_INPROC_SERVER,
                                   IID_ITfCategoryMgr, reinterpret_cast<void**>(&pCatMgr)))) {
        pCatMgr->RegisterGUID(GUID_TeluguKeyDisplayAttr, &display_attr_atom_);
        pCatMgr->Release();
    }

    ITfLangBarItemMgr* pLangBarMgr = nullptr;
    if (SUCCEEDED(thread_mgr_->QueryInterface(IID_ITfLangBarItemMgr, reinterpret_cast<void**>(&pLangBarMgr)))) {
        pLangBarMgr->AddItem(static_cast<ITfLangBarItemButton*>(this));
        pLangBarMgr->Release();
    }

    return S_OK;
}

STDMETHODIMP TeluguTSFService::Deactivate() {
    popup_.hide();
    if (composition_) {
        if (active_ctx_) {
            run_sync_edit(active_ctx_, EditOp::CommitText, to_wstring(engine_.preedit_telugu()));
        }
        if (composition_) {
            composition_->Release();
            composition_ = nullptr;
        }
    }
    if (active_ctx_) {
        active_ctx_->Release();
        active_ctx_ = nullptr;
    }
    engine_.reset_buffer();

    if (thread_mgr_) {
        ITfLangBarItemMgr* pLangBarMgr = nullptr;
        if (SUCCEEDED(thread_mgr_->QueryInterface(IID_ITfLangBarItemMgr, reinterpret_cast<void**>(&pLangBarMgr)))) {
            pLangBarMgr->RemoveItem(static_cast<ITfLangBarItemButton*>(this));
            pLangBarMgr->Release();
        }

        ITfKeystrokeMgr* pKeystrokeMgr = nullptr;
        if (SUCCEEDED(thread_mgr_->QueryInterface(IID_ITfKeystrokeMgr, reinterpret_cast<void**>(&pKeystrokeMgr)))) {
            pKeystrokeMgr->UnadviseKeyEventSink(client_id_);
            pKeystrokeMgr->Release();
        }

        if (thread_mgr_cookie_ != TF_INVALID_COOKIE) {
            ITfSource* pSource = nullptr;
            if (SUCCEEDED(thread_mgr_->QueryInterface(IID_ITfSource, reinterpret_cast<void**>(&pSource)))) {
                pSource->UnadviseSink(thread_mgr_cookie_);
                pSource->Release();
            }
            thread_mgr_cookie_ = TF_INVALID_COOKIE;
        }

        thread_mgr_->Release();
        thread_mgr_ = nullptr;
    }
    if (langbar_sink_) {
        langbar_sink_->Release();
        langbar_sink_ = nullptr;
    }
    client_id_ = TF_CLIENTID_NULL;
    return S_OK;
}

STDMETHODIMP TeluguTSFService::OnSetFocus(ITfDocumentMgr*, ITfDocumentMgr*) {
    popup_.hide();
    if (composition_ && active_ctx_) {
        run_sync_edit(active_ctx_, EditOp::CommitText, to_wstring(engine_.preedit_telugu()));
    }
    engine_.reset_buffer();
    return S_OK;
}

STDMETHODIMP TeluguTSFService::OnSetFocus(BOOL fForeground) {
    if (!fForeground) {
        popup_.hide();
    }
    return S_OK;
}

STDMETHODIMP TeluguTSFService::OnCompositionTerminated(TfEditCookie ecWrite, ITfComposition* pComp) {
    if (composition_ && pComp == composition_) {
        ITfRange* pRange = nullptr;
        if (active_ctx_ && SUCCEEDED(pComp->GetRange(&pRange)) && pRange) {
            clear_display_attr(ecWrite, active_ctx_, pRange);
            pRange->Release();
        }
        composition_->Release();
        composition_ = nullptr;
    }
    engine_.reset_buffer();
    popup_.hide();
    return S_OK;
}

STDMETHODIMP TeluguTSFService::EnumDisplayAttributeInfo(IEnumTfDisplayAttributeInfo** ppEnum) {
    if (!ppEnum) return E_INVALIDARG;
    *ppEnum = new TeluguEnumDisplayAttributeInfo();
    return S_OK;
}

STDMETHODIMP TeluguTSFService::GetDisplayAttributeInfo(REFGUID guid, ITfDisplayAttributeInfo** ppInfo) {
    if (!ppInfo) return E_INVALIDARG;
    *ppInfo = nullptr;
    if (IsEqualGUID(guid, GUID_TeluguKeyDisplayAttr)) {
        *ppInfo = new TeluguDisplayAttributeInfo();
        return S_OK;
    }
    return E_INVALIDARG;
}

STDMETHODIMP TeluguTSFService::GetInfo(TF_LANGBARITEMINFO* pInfo) {
    if (!pInfo) return E_INVALIDARG;
    pInfo->clsidService = CLSID_TeluguKeyTSF;
    pInfo->guidItem = GUID_TeluguKeyLangBarMode;
    pInfo->dwStyle = TF_LBI_STYLE_BTN_BUTTON | TF_LBI_STYLE_SHOWNINTRAY | TF_LBI_STYLE_TEXTCOLORICON;
    pInfo->ulSort = 0;
    wcsncpy_s(pInfo->szDescription, ARRAYSIZE(pInfo->szDescription), kServiceName, _TRUNCATE);
    return S_OK;
}

STDMETHODIMP TeluguTSFService::GetStatus(DWORD* pdwStatus) {
    if (!pdwStatus) return E_INVALIDARG;
    *pdwStatus = 0;
    return S_OK;
}

STDMETHODIMP TeluguTSFService::Show(BOOL) { return E_NOTIMPL; }

STDMETHODIMP TeluguTSFService::GetTooltipString(BSTR* pbstrToolTip) {
    if (!pbstrToolTip) return E_INVALIDARG;
    *pbstrToolTip = SysAllocString(L"Telugu Dual Keyboard (Ctrl+Space: Cycle Mode, CapsLock: EN Skip)");
    return *pbstrToolTip ? S_OK : E_OUTOFMEMORY;
}

STDMETHODIMP TeluguTSFService::OnClick(TfLBIClick, POINT, const RECT*) {
    if (composition_ && active_ctx_) {
        commit_active_sync(active_ctx_);
    }
    engine_.cycle_mode();
    notify_langbar_update();
    popup_.show_mode_toast(current_mode_toast());
    return S_OK;
}

STDMETHODIMP TeluguTSFService::InitMenu(ITfMenu*) { return E_NOTIMPL; }
STDMETHODIMP TeluguTSFService::OnMenuSelect(UINT) { return E_NOTIMPL; }

STDMETHODIMP TeluguTSFService::GetIcon(HICON* phIcon) {
    if (!phIcon) return E_INVALIDARG;
    *phIcon = reinterpret_cast<HICON>(
        LoadImageW(g_hInst, MAKEINTRESOURCEW(kIdAppIcon), IMAGE_ICON, 16, 16, LR_SHARED));
    return (*phIcon) ? S_OK : E_FAIL;
}

STDMETHODIMP TeluguTSFService::GetText(BSTR* pbstrText) {
    if (!pbstrText) return E_INVALIDARG;
    const wchar_t* txt = L"\u0C24\u0C46";
    if (engine_.mode() == telugukey::InputMode::InScript) txt = L"\u0C05";
    else if (engine_.mode() == telugukey::InputMode::English) txt = L"EN";
    *pbstrText = SysAllocString(txt);
    return *pbstrText ? S_OK : E_OUTOFMEMORY;
}

STDMETHODIMP TeluguTSFService::AdviseSink(REFIID riid, IUnknown* punk, DWORD* pdwCookie) {
    if (!IsEqualIID(riid, IID_ITfLangBarItemSink) || !punk || !pdwCookie) return E_INVALIDARG;
    if (langbar_sink_) return CONNECT_E_ADVISELIMIT;
    if (FAILED(punk->QueryInterface(IID_ITfLangBarItemSink, reinterpret_cast<void**>(&langbar_sink_)))) {
        return E_NOINTERFACE;
    }
    *pdwCookie = langbar_cookie_;
    return S_OK;
}

STDMETHODIMP TeluguTSFService::UnadviseSink(DWORD dwCookie) {
    if (dwCookie != langbar_cookie_ || !langbar_sink_) return CONNECT_E_NOCONNECTION;
    langbar_sink_->Release();
    langbar_sink_ = nullptr;
    return S_OK;
}

void TeluguTSFService::notify_langbar_update() {
    if (langbar_sink_) {
        langbar_sink_->OnUpdate(TF_LBI_TEXT | TF_LBI_ICON);
    }
}

std::wstring TeluguTSFService::current_mode_toast() const {
    switch (engine_.mode()) {
    case telugukey::InputMode::Tanglish:
        return L"\u0C24\u0C46 Tanglish (Phonetic)";
    case telugukey::InputMode::InScript:
        return L"\u0C05 Direct InScript";
    case telugukey::InputMode::English:
        return L"EN Skip Mode";
    }
    return L"";
}

void TeluguTSFService::run_sync_edit(ITfContext* pic, EditOp op, const std::wstring& text, bool show_popup) {
    if (!pic || client_id_ == TF_CLIENTID_NULL) return;
    if (active_ctx_ != pic) {
        if (active_ctx_) active_ctx_->Release();
        active_ctx_ = pic;
        active_ctx_->AddRef();
    }
    auto* sess = new EditSession(this, pic, op, text, show_popup);
    HRESULT hrSess = S_OK;
    pic->RequestEditSession(client_id_, sess, TF_ES_SYNC | TF_ES_READWRITE, &hrSess);
    sess->Release();
}

void TeluguTSFService::run_async_edit(ITfContext* pic, EditOp op, const std::wstring& text) {
    if (!pic || client_id_ == TF_CLIENTID_NULL) return;
    auto* sess = new EditSession(this, pic, op, text, false);
    HRESULT hrSess = S_OK;
    pic->RequestEditSession(client_id_, sess, TF_ES_ASYNCDONTCARE | TF_ES_READWRITE, &hrSess);
    sess->Release();
}

void TeluguTSFService::set_display_attr(TfEditCookie ec, ITfContext* pic, ITfRange* pRange) {
    if (display_attr_atom_ == TF_INVALID_GUIDATOM || !pic || !pRange) return;
    ITfProperty* pProp = nullptr;
    if (SUCCEEDED(pic->GetProperty(GUID_PROP_ATTRIBUTE, &pProp)) && pProp) {
        VARIANT var;
        VariantInit(&var);
        var.vt = VT_I4;
        var.lVal = static_cast<LONG>(display_attr_atom_);
        pProp->SetValue(ec, pRange, &var);
        VariantClear(&var);
        pProp->Release();
    }
}

void TeluguTSFService::clear_display_attr(TfEditCookie ec, ITfContext* pic, ITfRange* pRange) {
    if (!pic || !pRange) return;
    ITfProperty* pProp = nullptr;
    if (SUCCEEDED(pic->GetProperty(GUID_PROP_ATTRIBUTE, &pProp)) && pProp) {
        pProp->Clear(ec, pRange);
        pProp->Release();
    }
}

void TeluguTSFService::refresh_popup_at_caret(TfEditCookie ec, ITfContext* pic, ITfRange* pRange) {
    if (engine_.mode() != telugukey::InputMode::Tanglish ||
        engine_.raw_buffer().empty() || engine_.inline_escape()) {
        popup_.hide();
        return;
    }

    ensure_lexicon_loaded();
    auto cands_u16 = engine_.get_candidates(6);
    if (cands_u16.empty()) {
        popup_.hide();
        return;
    }

    POINT anchor = last_anchor_;
    int caretH = last_caret_h_;
    bool gotExt = false;

    if (pic && pRange) {
        ITfContextView* pView = nullptr;
        if (SUCCEEDED(pic->GetActiveView(&pView)) && pView) {
            RECT rc{};
            BOOL fClipped = FALSE;
            if (SUCCEEDED(pView->GetTextExt(ec, pRange, &rc, &fClipped)) &&
                (rc.left != 0 || rc.top != 0 || rc.right != rc.left || rc.bottom != rc.top)) {
                anchor.x = rc.left;
                anchor.y = rc.top;
                caretH = (rc.bottom > rc.top) ? (rc.bottom - rc.top) : 20;
                gotExt = true;
            }
            pView->Release();
        }
    }

    if (!gotExt) {
        GUITHREADINFO gti{};
        gti.cbSize = sizeof(gti);
        if (GetGUIThreadInfo(GetCurrentThreadId(), &gti) && gti.hwndCaret &&
            (gti.rcCaret.left != 0 || gti.rcCaret.top != 0 || gti.rcCaret.bottom != gti.rcCaret.top)) {
            POINT pt{gti.rcCaret.left, gti.rcCaret.top};
            ClientToScreen(gti.hwndCaret, &pt);
            anchor = pt;
            caretH = (gti.rcCaret.bottom > gti.rcCaret.top) ? (gti.rcCaret.bottom - gti.rcCaret.top) : 20;
        }
    }
    last_anchor_ = anchor;
    last_caret_h_ = caretH;

    std::vector<std::wstring> cands;
    cands.reserve(cands_u16.size());
    for (const auto& c : cands_u16) cands.push_back(to_wstring(c));

    std::wstring rawW = to_wstring(telugukey::utf8_to_u16(engine_.raw_buffer()));
    popup_.show_candidates(rawW, cands, engine_.selected_index(), anchor, caretH);
}

HRESULT TeluguTSFService::do_update_composition(TfEditCookie ec, ITfContext* pic,
                                                const std::wstring& text, bool show_popup) {
    if (!pic) return E_INVALIDARG;

    if (!composition_) {
        ITfInsertAtSelection* pIns = nullptr;
        ITfContextComposition* pCtxComp = nullptr;
        ITfRange* pRange = nullptr;
        if (SUCCEEDED(pic->QueryInterface(IID_ITfInsertAtSelection, reinterpret_cast<void**>(&pIns))) && pIns) {
            pIns->InsertTextAtSelection(ec, TF_IAS_QUERYONLY, nullptr, 0, &pRange);
            pIns->Release();
        }
        if (pRange &&
            SUCCEEDED(pic->QueryInterface(IID_ITfContextComposition, reinterpret_cast<void**>(&pCtxComp))) &&
            pCtxComp) {
            pCtxComp->StartComposition(ec, pRange, static_cast<ITfCompositionSink*>(this), &composition_);
            pCtxComp->Release();
        }
        if (pRange) pRange->Release();
    }

    if (!composition_) return E_FAIL;

    ITfRange* pCompRange = nullptr;
    if (SUCCEEDED(composition_->GetRange(&pCompRange)) && pCompRange) {
        pCompRange->SetText(ec, 0, text.c_str(), static_cast<LONG>(text.size()));
        set_display_attr(ec, pic, pCompRange);

        ITfRange* pSelRange = nullptr;
        if (SUCCEEDED(pCompRange->Clone(&pSelRange)) && pSelRange) {
            pSelRange->Collapse(ec, TF_ANCHOR_END);
            TF_SELECTION sel{};
            sel.range = pSelRange;
            sel.style.ase = TF_AE_NONE;
            sel.style.fInterimChar = FALSE;
            pic->SetSelection(ec, 1, &sel);
            pSelRange->Release();
        }

        if (show_popup) {
            refresh_popup_at_caret(ec, pic, pCompRange);
        } else {
            popup_.hide();
        }
        pCompRange->Release();
    }
    return S_OK;
}

HRESULT TeluguTSFService::do_commit_text(TfEditCookie ec, ITfContext* pic, const std::wstring& text) {
    if (!pic) return E_INVALIDARG;

    if (composition_) {
        ITfRange* pRange = nullptr;
        if (SUCCEEDED(composition_->GetRange(&pRange)) && pRange) {
            clear_display_attr(ec, pic, pRange);
            pRange->SetText(ec, 0, text.c_str(), static_cast<LONG>(text.size()));

            ITfRange* pSelRange = nullptr;
            if (SUCCEEDED(pRange->Clone(&pSelRange)) && pSelRange) {
                pSelRange->Collapse(ec, TF_ANCHOR_END);
                TF_SELECTION sel{};
                sel.range = pSelRange;
                sel.style.ase = TF_AE_NONE;
                sel.style.fInterimChar = FALSE;
                pic->SetSelection(ec, 1, &sel);
                pSelRange->Release();
            }
            pRange->Release();
        }
        composition_->EndComposition(ec);
        composition_->Release();
        composition_ = nullptr;
    } else if (!text.empty()) {
        do_insert_direct(ec, pic, text);
    }

    popup_.hide();
    return S_OK;
}

HRESULT TeluguTSFService::do_insert_direct(TfEditCookie ec, ITfContext* pic, const std::wstring& text) {
    if (!pic || text.empty()) return S_OK;
    ITfInsertAtSelection* pIns = nullptr;
    if (SUCCEEDED(pic->QueryInterface(IID_ITfInsertAtSelection, reinterpret_cast<void**>(&pIns))) && pIns) {
        ITfRange* pRange = nullptr;
        if (SUCCEEDED(pIns->InsertTextAtSelection(ec, 0, text.c_str(), static_cast<LONG>(text.size()), &pRange)) &&
            pRange) {
            pRange->Collapse(ec, TF_ANCHOR_END);
            TF_SELECTION sel{};
            sel.range = pRange;
            sel.style.ase = TF_AE_NONE;
            sel.style.fInterimChar = FALSE;
            pic->SetSelection(ec, 1, &sel);
            pRange->Release();
        }
        pIns->Release();
    }
    return S_OK;
}

void TeluguTSFService::commit_active_sync(ITfContext* pic, const std::wstring& suffix) {
    if (engine_.raw_buffer().empty()) {
        if (composition_) {
            run_sync_edit(pic, EditOp::CommitText, suffix);
        }
        return;
    }
    std::wstring chosen;
    if (!engine_.inline_escape() && engine_.mode() == telugukey::InputMode::Tanglish) {
        ensure_lexicon_loaded();
        auto res = engine_.commit_candidate(engine_.selected_index());
        chosen = to_wstring(res.committed_text);
    } else {
        chosen = to_wstring(engine_.preedit_telugu());
        engine_.reset_buffer();
    }
    run_sync_edit(pic, EditOp::CommitText, chosen + suffix);
}

void TeluguTSFService::commit_candidate_async(int index) {
    if (!active_ctx_ || engine_.raw_buffer().empty()) return;
    ensure_lexicon_loaded();
    auto res = engine_.commit_candidate(index);
    std::wstring chosen = to_wstring(res.committed_text);
    run_async_edit(active_ctx_, EditOp::CommitText, chosen);
}

STDMETHODIMP TeluguTSFService::OnTestKeyDown(ITfContext*, WPARAM wParam, LPARAM lParam, BOOL* pfEaten) {
    if (!pfEaten) return E_INVALIDARG;
    *pfEaten = FALSE;

    BOOL ctrlDown = (GetKeyState(VK_CONTROL) & 0x8000) != 0;
    BOOL altDown = (GetKeyState(VK_MENU) & 0x8000) != 0;
    BOOL shiftDown = (GetKeyState(VK_SHIFT) & 0x8000) != 0;
    BOOL winDown = ((GetKeyState(VK_LWIN) & 0x8000) != 0) || ((GetKeyState(VK_RWIN) & 0x8000) != 0);

    if (ctrlDown && !altDown && !winDown && wParam == VK_SPACE) {
        *pfEaten = TRUE;
        return S_OK;
    }
    if (wParam == VK_CAPITAL && !shiftDown && !ctrlDown && !altDown && !winDown) {
        *pfEaten = TRUE;
        return S_OK;
    }
    if (ctrlDown || altDown || winDown) return S_OK;
    if (engine_.mode() == telugukey::InputMode::English) return S_OK;

    const bool has_buf = !engine_.raw_buffer().empty();
    const bool popup_active = (engine_.mode() == telugukey::InputMode::Tanglish && has_buf && !engine_.inline_escape());

    if (popup_active && (wParam == VK_UP || wParam == VK_DOWN || wParam == VK_LEFT || wParam == VK_RIGHT)) {
        *pfEaten = TRUE;
        return S_OK;
    }
    if (wParam == VK_ESCAPE && has_buf) {
        *pfEaten = TRUE;
        return S_OK;
    }
    if (wParam == VK_BACK && has_buf) {
        *pfEaten = TRUE;
        return S_OK;
    }
    if ((wParam == VK_SPACE || wParam == VK_RETURN || wParam == VK_TAB) && has_buf) {
        *pfEaten = TRUE;
        return S_OK;
    }

    char ch = translate_vk_to_ascii(wParam, lParam, shiftDown);
    if (ch == '\0') return S_OK;

    if (engine_.mode() == telugukey::InputMode::InScript) {
        if (!telugukey::inscript_lookup(ch).empty()) *pfEaten = TRUE;
        return S_OK;
    }

    // Tanglish mode printable character
    if (ch == '\\' && !has_buf) {
        *pfEaten = TRUE;
        return S_OK;
    }
    if (has_buf || std::isalnum(static_cast<unsigned char>(ch)) != 0 || ch == '~' || ch == '@') {
        if (!has_buf && std::isdigit(static_cast<unsigned char>(ch)) != 0) {
            return S_OK;
        }
        *pfEaten = TRUE;
    }
    return S_OK;
}

STDMETHODIMP TeluguTSFService::OnKeyDown(ITfContext* pic, WPARAM wParam, LPARAM lParam, BOOL* pfEaten) {
    if (!pfEaten) return E_INVALIDARG;
    *pfEaten = FALSE;

    BOOL ctrlDown = (GetKeyState(VK_CONTROL) & 0x8000) != 0;
    BOOL altDown = (GetKeyState(VK_MENU) & 0x8000) != 0;
    BOOL shiftDown = (GetKeyState(VK_SHIFT) & 0x8000) != 0;
    BOOL winDown = ((GetKeyState(VK_LWIN) & 0x8000) != 0) || ((GetKeyState(VK_RWIN) & 0x8000) != 0);

    if (ctrlDown && !altDown && !winDown && wParam == VK_SPACE) {
        commit_active_sync(pic);
        engine_.cycle_mode();
        notify_langbar_update();
        popup_.show_mode_toast(current_mode_toast());
        *pfEaten = TRUE;
        return S_OK;
    }

    if (wParam == VK_CAPITAL && !shiftDown && !ctrlDown && !altDown && !winDown) {
        commit_active_sync(pic);
        engine_.toggle_english_skip();
        notify_langbar_update();
        popup_.show_mode_toast(current_mode_toast());
        *pfEaten = TRUE;
        return S_OK;
    }

    if (ctrlDown || altDown || winDown) return S_OK;
    if (engine_.mode() == telugukey::InputMode::English) return S_OK;

    const bool has_buf = !engine_.raw_buffer().empty();
    const bool popup_active = (engine_.mode() == telugukey::InputMode::Tanglish && has_buf && !engine_.inline_escape());

    if (popup_active && (wParam == VK_UP || wParam == VK_DOWN || wParam == VK_LEFT || wParam == VK_RIGHT)) {
        ensure_lexicon_loaded();
        int delta = (wParam == VK_DOWN || wParam == VK_RIGHT) ? 1 : -1;
        engine_.move_selection(delta);
        run_sync_edit(pic, EditOp::UpdateComposition, to_wstring(engine_.preedit_telugu()), true);
        *pfEaten = TRUE;
        return S_OK;
    }

    if (wParam == VK_ESCAPE && has_buf) {
        engine_.reset_buffer();
        run_sync_edit(pic, EditOp::CommitText, L"");
        *pfEaten = TRUE;
        return S_OK;
    }

    if (wParam == VK_BACK && has_buf) {
        auto res = engine_.process_key("BACKSPACE");
        if (engine_.raw_buffer().empty()) {
            run_sync_edit(pic, EditOp::CommitText, L"");
        } else {
            run_sync_edit(pic, EditOp::UpdateComposition, to_wstring(res.preedit_text), !engine_.inline_escape());
        }
        *pfEaten = TRUE;
        return S_OK;
    }

    if ((wParam == VK_SPACE || wParam == VK_RETURN || wParam == VK_TAB) && has_buf) {
        std::wstring suffix;
        if (wParam == VK_SPACE) suffix = L" ";
        else if (wParam == VK_TAB) suffix = L"\t";
        commit_active_sync(pic, suffix);
        *pfEaten = TRUE;
        return S_OK;
    }

    char ch = translate_vk_to_ascii(wParam, lParam, shiftDown);
    if (ch == '\0') return S_OK;

    if (engine_.mode() == telugukey::InputMode::InScript) {
        auto mapped = telugukey::inscript_lookup(ch);
        if (!mapped.empty()) {
            run_sync_edit(pic, EditOp::InsertDirect, to_wstring(mapped));
            *pfEaten = TRUE;
        }
        return S_OK;
    }

    ensure_lexicon_loaded();
    std::string tok(1, ch);
    auto res = engine_.process_key(tok);

    if (!res.committed_text.empty() && engine_.raw_buffer().empty()) {
        std::wstring committed = to_wstring(res.committed_text);
        if (!res.consumed) {
            committed.push_back(static_cast<wchar_t>(static_cast<unsigned char>(ch)));
        }
        run_sync_edit(pic, EditOp::CommitText, committed);
        *pfEaten = TRUE;
        return S_OK;
    }

    if (res.consumed) {
        run_sync_edit(pic, EditOp::UpdateComposition, to_wstring(res.preedit_text),
                      !engine_.inline_escape() && !engine_.raw_buffer().empty());
        *pfEaten = TRUE;
        return S_OK;
    }

    if (has_buf) {
        std::wstring text = to_wstring(res.committed_text);
        text.push_back(static_cast<wchar_t>(static_cast<unsigned char>(ch)));
        run_sync_edit(pic, EditOp::CommitText, text);
        *pfEaten = TRUE;
    }
    return S_OK;
}

// ============================================================================
// COM Class Factory & Registration
// ============================================================================
class TeluguClassFactory final : public IClassFactory {
public:
    STDMETHODIMP QueryInterface(REFIID riid, void** ppv) override {
        if (!ppv) return E_INVALIDARG;
        *ppv = nullptr;
        if (IsEqualIID(riid, IID_IUnknown) || IsEqualIID(riid, IID_IClassFactory)) {
            *ppv = static_cast<IClassFactory*>(this);
            DllAddRef();
            return S_OK;
        }
        return E_NOINTERFACE;
    }
    STDMETHODIMP_(ULONG) AddRef() override {
        DllAddRef();
        return 2;
    }
    STDMETHODIMP_(ULONG) Release() override {
        DllRelease();
        return 1;
    }
    STDMETHODIMP CreateInstance(IUnknown* pUnkOuter, REFIID riid, void** ppv) override {
        if (pUnkOuter) return CLASS_E_NOAGGREGATION;
        if (!ppv) return E_INVALIDARG;
        auto* svc = new TeluguTSFService();
        HRESULT hr = svc->QueryInterface(riid, ppv);
        svc->Release();
        return hr;
    }
    STDMETHODIMP LockServer(BOOL fLock) override {
        if (fLock) DllAddRef();
        else DllRelease();
        return S_OK;
    }
};

TeluguClassFactory g_factory;

bool register_com_clsid(const wchar_t* dllPath) {
    std::wstring keyPath = std::wstring(L"CLSID\\") + kClsidStr;
    HKEY hKey = nullptr;
    if (RegCreateKeyExW(HKEY_CLASSES_ROOT, keyPath.c_str(), 0, nullptr, REG_OPTION_NON_VOLATILE,
                        KEY_WRITE, nullptr, &hKey, nullptr) != ERROR_SUCCESS) {
        return false;
    }
    RegSetValueExW(hKey, nullptr, 0, REG_SZ, reinterpret_cast<const BYTE*>(kServiceName),
                   static_cast<DWORD>((wcslen(kServiceName) + 1) * sizeof(wchar_t)));

    HKEY hInproc = nullptr;
    if (RegCreateKeyExW(hKey, L"InprocServer32", 0, nullptr, REG_OPTION_NON_VOLATILE,
                        KEY_WRITE, nullptr, &hInproc, nullptr) == ERROR_SUCCESS) {
        RegSetValueExW(hInproc, nullptr, 0, REG_SZ, reinterpret_cast<const BYTE*>(dllPath),
                       static_cast<DWORD>((wcslen(dllPath) + 1) * sizeof(wchar_t)));
        constexpr wchar_t kModel[] = L"Apartment";
        RegSetValueExW(hInproc, L"ThreadingModel", 0, REG_SZ, reinterpret_cast<const BYTE*>(kModel),
                       sizeof(kModel));
        RegCloseKey(hInproc);
    }
    RegCloseKey(hKey);
    return true;
}

void unregister_com_clsid() {
    std::wstring keyPath = std::wstring(L"CLSID\\") + kClsidStr;
    RegDeleteTreeW(HKEY_CLASSES_ROOT, keyPath.c_str());
}

void toggle_input_profile_tip(BOOL enable) {
    HMODULE hInput = LoadLibraryW(L"input.dll");
    if (!hInput) return;
    using PfnInstallLayoutOrTip = BOOL(WINAPI*)(LPCWSTR, DWORD);
    auto fn = reinterpret_cast<PfnInstallLayoutOrTip>(GetProcAddress(hInput, "InstallLayoutOrTip"));
    if (fn) {
        fn(kProfileTipStr, enable ? 0 : 0x00000001 /*ILOT_UNINSTALL*/);
    }
    FreeLibrary(hInput);
}

}  // namespace

BOOL APIENTRY DllMain(HINSTANCE hInst, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        g_hInst = hInst;
        DisableThreadLibraryCalls(hInst);
    }
    return TRUE;
}

STDAPI DllCanUnloadNow(void) { return (g_dllRefCount == 0) ? S_OK : S_FALSE; }

STDAPI DllGetClassObject(REFCLSID rclsid, REFIID riid, void** ppv) {
    if (!ppv) return E_INVALIDARG;
    *ppv = nullptr;
    if (!IsEqualCLSID(rclsid, CLSID_TeluguKeyTSF)) return CLASS_E_CLASSNOTAVAILABLE;
    return g_factory.QueryInterface(riid, ppv);
}

STDAPI DllRegisterServer(void) {
    wchar_t dllPath[MAX_PATH]{};
    GetModuleFileNameW(g_hInst, dllPath, MAX_PATH);

    if (!register_com_clsid(dllPath)) {
        return SELFREG_E_CLASS;
    }

    HRESULT hrInit = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);

    ITfCategoryMgr* pCatMgr = nullptr;
    if (SUCCEEDED(CoCreateInstance(CLSID_TF_CategoryMgr, nullptr, CLSCTX_INPROC_SERVER,
                                   IID_ITfCategoryMgr, reinterpret_cast<void**>(&pCatMgr))) && pCatMgr) {
        const GUID* cats[] = {
            &kCatTipKeyboard,
            &kCatCategoryOfTip,
            &kCatDisplayAttrProvider,
            &kCatSecureMode,
            &kCatUIElementEnabled,
            &kCatInputModeComp,
            &kCatComless,
            &kCatImmersiveSupport,
            &kCatSystraySupport,
        };
        for (const GUID* cat : cats) {
            pCatMgr->RegisterCategory(CLSID_TeluguKeyTSF, *cat, CLSID_TeluguKeyTSF);
        }
        pCatMgr->Release();
    }

    ITfInputProcessorProfileMgr* pProfMgr = nullptr;
    HRESULT hr = CoCreateInstance(CLSID_TF_InputProcessorProfiles, nullptr, CLSCTX_INPROC_SERVER,
                                  IID_ITfInputProcessorProfileMgr, reinterpret_cast<void**>(&pProfMgr));
    if (SUCCEEDED(hr) && pProfMgr) {
        hr = pProfMgr->RegisterProfile(
            CLSID_TeluguKeyTSF,
            kTeluguLangId,
            GUID_TeluguKeyProfile,
            kServiceName,
            static_cast<ULONG>(wcslen(kServiceName)),
            dllPath,
            static_cast<ULONG>(wcslen(dllPath)),
            0,
            nullptr,
            0,
            TRUE,
            0);
        pProfMgr->Release();
    }

    if (SUCCEEDED(hrInit)) CoUninitialize();
    return SUCCEEDED(hr) ? S_OK : hr;
}

STDAPI DllUnregisterServer(void) {
    HRESULT hrInit = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);

    toggle_input_profile_tip(FALSE);

    ITfInputProcessorProfileMgr* pProfMgr = nullptr;
    if (SUCCEEDED(CoCreateInstance(CLSID_TF_InputProcessorProfiles, nullptr, CLSCTX_INPROC_SERVER,
                                   IID_ITfInputProcessorProfileMgr, reinterpret_cast<void**>(&pProfMgr))) &&
        pProfMgr) {
        pProfMgr->UnregisterProfile(CLSID_TeluguKeyTSF, kTeluguLangId, GUID_TeluguKeyProfile, 0);
        pProfMgr->Release();
    }

    ITfCategoryMgr* pCatMgr = nullptr;
    if (SUCCEEDED(CoCreateInstance(CLSID_TF_CategoryMgr, nullptr, CLSCTX_INPROC_SERVER,
                                   IID_ITfCategoryMgr, reinterpret_cast<void**>(&pCatMgr))) && pCatMgr) {
        const GUID* cats[] = {
            &kCatTipKeyboard,
            &kCatCategoryOfTip,
            &kCatDisplayAttrProvider,
            &kCatSecureMode,
            &kCatUIElementEnabled,
            &kCatInputModeComp,
            &kCatComless,
            &kCatImmersiveSupport,
            &kCatSystraySupport,
        };
        for (const GUID* cat : cats) {
            pCatMgr->UnregisterCategory(CLSID_TeluguKeyTSF, *cat, CLSID_TeluguKeyTSF);
        }
        pCatMgr->Release();
    }

    unregister_com_clsid();
    if (SUCCEEDED(hrInit)) CoUninitialize();
    return S_OK;
}

extern "C" void CALLBACK EnableProfile(HWND, HINSTANCE, LPSTR, int) {
    toggle_input_profile_tip(TRUE);
}

extern "C" void CALLBACK DisableProfile(HWND, HINSTANCE, LPSTR, int) {
    toggle_input_profile_tip(FALSE);
}
