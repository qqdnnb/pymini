package dev.pymini.app;

import android.app.Activity;
import android.content.res.AssetManager;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.view.ViewGroup;
import android.webkit.ConsoleMessage;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

/**
 * pymini 安卓壳：一个 WebView 里跑 Pyodide（CPython/WASM）+ CodeMirror 编辑器。
 *
 * 资源通过 https://appassets.pymini.local/ 这个假域名提供，这样页面的 fetch/XHR
 * 不会因为 file:// 同源限制而失败（Pyodide 需要 fetch wasm 和 stdlib）。
 */
public class MainActivity extends Activity {
    private static final String HOST = "appassets.pymini.local";
    private static final String TAG = "pymini";
    private WebView web;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        setContentView(web, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setTextZoom(100);

        web.setWebViewClient(new AssetClient());
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {
                Log.i(TAG, message.message() + " @" + message.lineNumber());
                return true;
            }
        });
        web.loadUrl("https://" + HOST + "/index.html");
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
            return;
        }
        super.onBackPressed();
    }

    private class AssetClient extends WebViewClient {
        private final Map<String, String> mime = new HashMap<>();

        AssetClient() {
            mime.put("html", "text/html");
            mime.put("js", "application/javascript");
            mime.put("css", "text/css");
            mime.put("json", "application/json");
            mime.put("wasm", "application/wasm");
            mime.put("zip", "application/zip");
            mime.put("py", "text/x-python; charset=utf-8");
            mime.put("txt", "text/plain; charset=utf-8");
            mime.put("map", "application/json");
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            if (uri == null || !HOST.equals(uri.getHost())) {
                return null;
            }
            String path = uri.getPath() == null ? "/" : uri.getPath();
            if (path.startsWith("/")) {
                path = path.substring(1);
            }
            if (path.isEmpty()) {
                path = "index.html";
            }
            String extension = "";
            int dot = path.lastIndexOf('.');
            if (dot >= 0) {
                extension = path.substring(dot + 1).toLowerCase();
            }
            Map<String, String> headers = new HashMap<>();
            headers.put("Access-Control-Allow-Origin", "*");
            headers.put("Cache-Control", "no-cache");
            try {
                InputStream stream = getAssets().open(path);
                return new WebResourceResponse(mime.getOrDefault(extension, "application/octet-stream"),
                        null, 200, "OK", headers, stream);
            } catch (IOException err) {
                Log.w(TAG, "missing asset: " + path);
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", headers,
                        new ByteArrayInputStream(("missing: " + path)
                                .getBytes(StandardCharsets.UTF_8)));
            }
        }
    }
}
