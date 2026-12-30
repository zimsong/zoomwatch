package io.github.zimsong.watch;

import android.app.Activity;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.hardware.biometrics.BiometricPrompt;
import android.net.Uri;
import android.net.http.SslError;
import android.os.*;
import android.security.keystore.*;
import android.util.Base64;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.security.KeyStore;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;

/**
 * 왓치 앱. 왓치 보드(board)를 보여 주고, '더블체크'를 누르면 그 위에 대한항공 화면(air)을 띄운다.
 * 비밀번호는 주인이 대한항공 화면에 직접 넣는다. 앱은 그 값을 읽거나 저장하지 않고, 브라우저 정보도 꾸미지 않는다.
 * 읽는 순서는 보드의 check.js 가 정한다. 두 화면은 서로 다른 주소를 열 수 없다.
 */
public class MainActivity extends Activity {
    static final String BOARD = "https://zimsong.github.io/zoomwatch/", AIR = "https://www.koreanair.com";
    static final String ALIAS = "watch-finger";
    WebView board, air; FrameLayout root; LinearLayout pane; TextView strip, cover; Button act; View shade; ProgressBar spin;
    SharedPreferences prefs;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        /*TEST*/
        prefs = getSharedPreferences("finger", MODE_PRIVATE);
        root = new FrameLayout(this); root.setBackgroundColor(0xFFF3F5F8); setContentView(root);
        board = new WebView(this); setup(board); board.setBackgroundColor(0xFFF3F5F8);
        board.addJavascriptInterface(new Bridge(), "WatchApp");
        board.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if (!r.isForMainFrame() || r.getUrl().toString().startsWith(BOARD)) return false;
                outside(r.getUrl()); return true;
            }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) { if (r.isForMainFrame()) offline(); }
            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) { closeAir(); root.removeView(board); board.destroy(); board = null; recreate(); return true; }   // 휴대폰이 메모리를 비우느라 화면을 닫았을 때 앱이 꺼지지 않고 다시 연다
        });
        root.addView(board);
        board.loadUrl(BOARD);
    }

    void setup(WebView w) {
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setUseWideViewPort(true); s.setLoadWithOverviewMode(true);
        s.setAllowFileAccess(false); s.setAllowContentAccess(false); s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW); s.setGeolocationEnabled(false);
        s.setTextZoom(100);
        w.setWebChromeClient(new WebChromeClient());
    }
    void offline() {
        board.loadDataWithBaseURL(null, "<meta name=viewport content='width=device-width'><body style='font:16px sans-serif;padding:40px 24px;text-align:center'><p>인터넷에 연결되지 않아 왓치를 열지 못했어요.</p><p><a href='" + BOARD + "'>다시 열기</a></p>", "text/html", "utf-8", null);
    }
    void outside(Uri u) { if ("https".equals(u.getScheme())) try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (ActivityNotFoundException e) { toast("열 수 있는 앱이 없어요."); } }
    void toast(String t) { Toast.makeText(this, t, Toast.LENGTH_LONG).show(); }

    // ---- 대한항공 화면 ----
    static boolean airUrl(Uri u) { return (u.getScheme() + "://" + u.getHost()).equals(AIR) || ("https".equals(u.getScheme()) && u.getHost() != null && u.getHost().endsWith(".koreanair.com")); }
    void openAir() {
        if (air != null) closeAir();
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        pane = new LinearLayout(this); pane.setOrientation(LinearLayout.VERTICAL); pane.setBackgroundColor(Color.WHITE); pane.setClickable(true);
        LinearLayout top = new LinearLayout(this); top.setGravity(Gravity.CENTER_VERTICAL); top.setBackgroundColor(0xFFE7F0FB); top.setPadding(dp(14), dp(8), dp(6), dp(8));
        strip = new TextView(this); strip.setTextSize(14); strip.setTextColor(0xFF14304F); strip.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        act = small("", v -> { act.setVisibility(View.GONE); event("action", ""); }); act.setVisibility(View.GONE);
        top.addView(strip, new LinearLayout.LayoutParams(0, -2, 1f)); top.addView(act); top.addView(small("닫기", v -> event("cancel", "")));
        air = new WebView(this); setup(air); CookieManager.getInstance().setAcceptCookie(true);
        air.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if (!r.isForMainFrame() || airUrl(r.getUrl())) return false;
                toast("대한항공 밖의 주소라서 열지 않았어요."); return true;
            }
            @Override public void onReceivedHttpError(WebView v, WebResourceRequest r, WebResourceResponse e) { if (r.isForMainFrame() && e.getStatusCode() >= 400) event("http", "" + e.getStatusCode()); }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) { if (r.isForMainFrame()) event("error", "" + e.getErrorCode()); }
            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) { event("error", "memory"); return true; }
            @Override public void onReceivedSslError(WebView v, SslErrorHandler k, SslError e) { k.cancel(); event("error", "ssl"); }
        });
        FrameLayout box = new FrameLayout(this); box.addView(air);
        // 읽는 동안에는 화면을 덮어 잘못 눌리지 않게 한다
        LinearLayout s = new LinearLayout(this); s.setOrientation(LinearLayout.VERTICAL); s.setGravity(Gravity.CENTER); s.setBackgroundColor(0xF2F3F5F8); s.setClickable(true); s.setPadding(dp(24), dp(24), dp(24), dp(24));
        spin = new ProgressBar(this); cover = new TextView(this); cover.setTextSize(18); cover.setTextColor(0xFF14304F); cover.setGravity(Gravity.CENTER); cover.setPadding(0, dp(16), 0, 0);
        s.addView(spin, new LinearLayout.LayoutParams(dp(44), dp(44))); s.addView(cover); s.setVisibility(View.GONE); shade = s; box.addView(s);
        pane.addView(top); pane.addView(box, new LinearLayout.LayoutParams(-1, 0, 1f)); root.addView(pane);
    }
    void closeAir() {
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        ((android.view.inputmethod.InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(root.getWindowToken(), 0);
        if (air == null) return;
        root.removeView(pane); air.stopLoading(); air.clearCache(true); air.clearFormData(); air.clearHistory(); air.destroy(); air = null; pane = null;
        // 로그인 기록 지우기. 왓치 보드는 쿠키를 쓰지 않고, 보드가 이 휴대폰에 둔 것(localStorage)은 건드리지 않는다
        CookieManager.getInstance().removeAllCookies(ok -> CookieManager.getInstance().flush()); WebStorage.getInstance().deleteOrigin(AIR);
    }
    void event(String k, String v) { js("window.__watch&&__watch.ev(" + q(k) + "," + q(v) + ")"); }
    void js(String s) { if (board != null) board.evaluateJavascript(s, null); }
    static String q(String s) { return org.json.JSONObject.quote(s); }

    // ---- 보드가 부르는 것 ----
    class Bridge {
        @JavascriptInterface public int version() { try { return getPackageManager().getPackageInfo(getPackageName(), 0).versionCode; } catch (PackageManager.NameNotFoundException e) { return 0; } }
        @JavascriptInterface public void open() { ui(() -> openAir()); }
        @JavascriptInterface public void go(String u) { ui(() -> { if (air != null && airUrl(Uri.parse(u))) air.loadUrl(u); }); }
        @JavascriptInterface public void run(int id, String code) { ui(() -> { if (air == null || air.getUrl() == null || !airUrl(Uri.parse(air.getUrl()))) js("__watch.cb(" + id + ",null)"); else air.evaluateJavascript(code, v -> js("__watch.cb(" + id + "," + (v == null ? "null" : v) + ")")); }); }
        @JavascriptInterface public void say(String t) { ui(() -> { if (air != null) { act.setVisibility(View.GONE); strip.setText(t); } }); }
        @JavascriptInterface public void ask(String t, String label) { ui(() -> { if (air != null) { strip.setText(t); act.setText(label); act.setVisibility(View.VISIBLE); } }); }
        @JavascriptInterface public void cover(String t) { ui(() -> { if (air != null) { cover.setText(t); shade.setVisibility(t.isEmpty() ? View.GONE : View.VISIBLE); } }); }
        @JavascriptInterface public void close() { ui(() -> closeAir()); }
        @JavascriptInterface public void copyAndChat(String t) { ui(() -> { ((ClipboardManager) getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("왓치", t)); toast("복사했어요. 채팅에 붙여넣어 주세요."); outside(Uri.parse("https://claude.ai/messages")); }); }
        @JavascriptInterface public String fingerProblem() {
            if (Build.VERSION.SDK_INT < 28) return "이 휴대폰의 안드로이드 버전에서는 지문 열기를 쓸 수 없어요.";
            if (Build.VERSION.SDK_INT >= 29) { int c = Build.VERSION.SDK_INT >= 30 ? getSystemService(android.hardware.biometrics.BiometricManager.class).canAuthenticate(android.hardware.biometrics.BiometricManager.Authenticators.BIOMETRIC_STRONG) : getSystemService(android.hardware.biometrics.BiometricManager.class).canAuthenticate(); if (c != 0) return "휴대폰 설정에 지문이 등록되어 있는지 봐 주세요."; }
            return "";
        }
        @JavascriptInterface public void fingerSave(int id, String secret) { ui(() -> finger(id, secret)); }
        @JavascriptInterface public void fingerOpen(int id) { ui(() -> finger(id, null)); }
    }
    void ui(Runnable r) { runOnUiThread(r); }

    // ---- 지문: 보드를 여는 열쇠를 휴대폰 보안 저장소의 열쇠로 잠가 둔다. 지문이 맞아야만 풀린다 ----
    void done(int id, boolean ok, String v) { js("__finger(" + id + "," + ok + "," + q(v) + ")"); }
    void finger(int id, String secret) {
        if (Build.VERSION.SDK_INT < 28) { done(id, false, "unsupported"); return; }
        try {
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore"); ks.load(null); Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            if (secret != null) {
                KeyGenerator g = KeyGenerator.getInstance("AES", "AndroidKeyStore");
                g.init(new KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT).setKeySize(256).setBlockModes("GCM").setEncryptionPaddings("NoPadding").setUserAuthenticationRequired(true).setInvalidatedByBiometricEnrollment(true).build());
                c.init(Cipher.ENCRYPT_MODE, g.generateKey());
            } else {
                String iv = prefs.getString("iv", null); SecretKey k = (SecretKey) ks.getKey(ALIAS, null);
                if (iv == null || k == null) { done(id, false, "no-key"); return; }
                c.init(Cipher.DECRYPT_MODE, k, new GCMParameterSpec(128, Base64.decode(iv, 0)));
            }
            BiometricPrompt p = new BiometricPrompt.Builder(this).setTitle(secret != null ? "지문으로 열기 켜기" : "왓치 열기").setNegativeButton("취소", getMainExecutor(), (d, w) -> done(id, false, "cancel")).build();
            p.authenticate(new BiometricPrompt.CryptoObject(c), new CancellationSignal(), getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
                @Override public void onAuthenticationError(int code, CharSequence m) { done(id, false, code == BiometricPrompt.BIOMETRIC_ERROR_LOCKOUT || code == BiometricPrompt.BIOMETRIC_ERROR_LOCKOUT_PERMANENT ? "lockout" : "cancel"); }
                @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) {
                    try {
                        Cipher x = r.getCryptoObject().getCipher();
                        if (secret != null) { byte[] e = x.doFinal(secret.getBytes("UTF-8")); prefs.edit().putString("iv", Base64.encodeToString(x.getIV(), Base64.NO_WRAP)).putString("key", Base64.encodeToString(e, Base64.NO_WRAP)).apply(); done(id, true, ""); }
                        else done(id, true, new String(x.doFinal(Base64.decode(prefs.getString("key", ""), 0)), "UTF-8"));
                    } catch (Exception e) { done(id, false, "crypto"); }
                }
            });
        } catch (Exception e) { done(id, false, e instanceof KeyPermanentlyInvalidatedException ? "changed" : "crypto"); }   // 휴대폰에 지문을 새로 등록하면 다시 켜야 한다
    }

    Button small(String t, View.OnClickListener f) { Button b = new Button(this, null, android.R.attr.borderlessButtonStyle); b.setText(t); b.setAllCaps(false); b.setTextSize(14); b.setTextColor(0xFF1D6FD6); b.setMinWidth(0); b.setMinimumWidth(0); b.setMinHeight(dp(48)); b.setPadding(dp(12), 0, dp(12), 0); b.setOnClickListener(f); return b; }
    int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    @Override public void onBackPressed() { if (air != null) { if (shade.getVisibility() == View.VISIBLE) event("cancel", ""); else if (air.canGoBack()) air.goBack(); else event("cancel", ""); } else moveTaskToBack(true); }
    @Override protected void onDestroy() { closeAir(); if (board != null) { root.removeAllViews(); board.destroy(); board = null; } super.onDestroy(); }
}
