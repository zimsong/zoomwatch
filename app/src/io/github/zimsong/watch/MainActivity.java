package io.github.zimsong.watch;

import android.app.Activity;
import android.graphics.Color;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.webkit.*;
import android.widget.*;

/**
 * 시험판: 대한항공 로그인과 예약 목록이 앱 안에서 열리는지만 본다.
 * 비밀번호는 대한항공 화면에 직접 넣고, 앱은 그 값을 읽거나 저장하지 않는다. 브라우저 정보도 꾸미지 않는다.
 * 막히면 다시 시도하지 않고 멈춘다. 예약을 바꾸는 버튼은 누르지 않는다.
 */
public class MainActivity extends Activity {
    static final String LOGIN = "https://www.koreanair.com/login?hl=ko", LIST = "https://www.koreanair.com/reservation/list?hl=ko";
    // 화면에 무엇이 떠 있는지만 본다: 비밀번호 칸이 있는지, 예약 상세보기 버튼이 몇 개인지, 차단 안내인지
    static final String LOOK = "(function(){var pw=0,n=0;function w(r){var a=r.querySelectorAll('*');for(var i=0;i<a.length;i++){var e=a[i];"
        + "if(e.tagName==='INPUT'&&e.type==='password'&&e.getClientRects().length)pw=1;"
        + "if(e.tagName==='BUTTON'&&(e.textContent||'').indexOf('예약 상세보기')>=0)n++;"
        + "if(e.shadowRoot)w(e.shadowRoot);}}w(document);"
        + "var t=document.title+' '+(document.body?document.body.innerText.slice(0,300):'');"
        + "if(!n){var m=(document.body?document.body.innerText:'').match(/(예약번호|Booking (Reference|No|Number|Code)|Reservation (No|Number|Code))[^A-Z0-9]{0,6}[A-Z0-9]{6}\\b/g);n=m?m.length:0;}"
        + "return pw+'|'+n+'|'+(/access denied|접근이 거부|접속이 차단/i.test(t)?1:0);})()";

    WebView web; TextView status; final Handler h = new Handler(Looper.getMainLooper());
    boolean started, blocked, wantList; int waited;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL); root.setBackgroundColor(Color.WHITE);
        status = new TextView(this); status.setTextSize(16); status.setTextColor(0xFF14304F); status.setBackgroundColor(0xFFE7F0FB);
        int p = dp(14); status.setPadding(p, p, p, p); status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout row = new LinearLayout(this); row.setPadding(dp(6), dp(2), dp(6), dp(2));
        row.addView(button("1. 로그인", v -> openLogin()), cell());
        row.addView(button("2. 예약 목록", v -> openList()), cell());
        row.addView(button("3. 지우기", v -> wipe("로그인 기록을 이 앱에서 지웠어요. 앱을 닫으셔도 돼요.")), cell());
        web = new WebView(this);
        root.addView(status); root.addView(row); root.addView(web, new LinearLayout.LayoutParams(-1, 0, 1f));
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setUseWideViewPort(true); s.setLoadWithOverviewMode(true);
        s.setAllowFileAccess(false); s.setAllowContentAccess(false); s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setGeolocationEnabled(false);
        CookieManager.getInstance().setAcceptCookie(true);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if (!r.isForMainFrame() || ours(r.getUrl())) return false;
                say("대한항공 밖의 주소라서 열지 않았어요: " + r.getUrl().getHost()); return true;
            }
            @Override public void onReceivedHttpError(WebView v, WebResourceRequest r, WebResourceResponse e) {
                if (r.isForMainFrame()) stop("대한항공이 화면을 열어 주지 않았어요 (번호 " + e.getStatusCode() + ").");
            }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) stop("화면을 열지 못했어요 (" + e.getErrorCode() + "). 인터넷 연결을 확인해 주세요.");
            }
            @Override public void onReceivedSslError(WebView v, SslErrorHandler k, SslError e) { k.cancel(); stop("안전한 연결이 아니라서 멈췄어요."); }
        });
        // 지난번에 남은 로그인이 있으면 지우고 시작한다
        wipe("대한항공 로그인이 이 앱 안에서 열리는지 보는 시험판이에요. '1. 로그인'을 눌러 주세요.");
    }

    void openLogin() { begin(false); say("로그인 화면을 여는 중이에요."); web.loadUrl(LOGIN); }
    void openList() {
        if (!started) { say("먼저 '1. 로그인'을 눌러 로그인해 주세요."); return; }
        begin(true); say("예약 목록을 여는 중이에요."); web.loadUrl(LIST);
    }
    void begin(boolean list) { started = true; blocked = false; wantList = list; waited = 0; h.removeCallbacksAndMessages(null); h.postDelayed(this::look, 1500); }

    void look() {
        if (blocked || !started) return;
        web.evaluateJavascript(LOOK, v -> {
            if (blocked || !started || v == null) return;
            String[] a = v.replace("\"", "").split("\\|"); waited++;
            if (a.length == 3) {
                if (a[2].equals("1")) { stop("대한항공이 접속을 막았어요."); return; }
                if (wantList && !a[1].equals("0")) { say("성공이에요. 앱 안에서 예약 " + a[1] + "건이 보여요. 이 화면을 캡처해서 보내 주세요. 끝나면 '3. 지우기'를 눌러 주세요."); return; }
                if (a[0].equals("1")) say(wantList ? "로그인이 안 된 상태예요. 아래에서 로그인한 뒤 '2. 예약 목록'을 다시 눌러 주세요."
                    : "로그인 화면이 열렸어요. 아래에 직접 로그인한 뒤 '2. 예약 목록'을 눌러 주세요. 비밀번호는 앱에 저장되지 않아요.");
                else if (waited > 30) say(wantList ? "예약 목록이 아직 안 보여요. 이 화면을 캡처해서 보내 주세요." : "로그인을 마치셨으면 '2. 예약 목록'을 눌러 주세요. 빈 화면이면 캡처해서 보내 주세요.");
            }
            if (waited < 600) h.postDelayed(this::look, 1000);
        });
    }

    void stop(String why) { blocked = true; h.removeCallbacksAndMessages(null); say(why + " 다시 시도하지 않고 멈췄어요. 이 화면을 캡처해서 보내 주세요."); }
    void wipe(String msg) {
        started = false; blocked = false; h.removeCallbacksAndMessages(null); web.stopLoading(); web.loadUrl("about:blank"); web.clearHistory(); web.clearCache(true); web.clearFormData();
        WebStorage.getInstance().deleteAllData(); CookieManager.getInstance().removeAllCookies(ok -> CookieManager.getInstance().flush()); say(msg);
    }

    static boolean ours(Uri u) { String x = u.getHost(); return "https".equals(u.getScheme()) && x != null && (x.equals("koreanair.com") || x.endsWith(".koreanair.com")); }
    void say(String t) { if (!t.contentEquals(status.getText())) status.setText(t); }
    int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    LinearLayout.LayoutParams cell() { return new LinearLayout.LayoutParams(0, -2, 1f); }
    Button button(String t, View.OnClickListener f) { Button b = new Button(this); b.setText(t); b.setAllCaps(false); b.setTextSize(14); b.setMinHeight(dp(48)); b.setGravity(Gravity.CENTER); b.setOnClickListener(f); return b; }
    @Override public void onBackPressed() { if (started && web.canGoBack()) web.goBack(); else super.onBackPressed(); }
    @Override protected void onDestroy() { if (isFinishing()) wipe(""); web.destroy(); super.onDestroy(); }
}
