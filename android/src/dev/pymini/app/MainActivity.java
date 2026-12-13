package dev.pymini.app;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.app.PendingIntent;
import android.content.pm.PackageInstaller;
import android.content.res.AssetManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.util.Log;
import android.view.ViewGroup;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import org.json.JSONException;
import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.FileOutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.io.File;
import java.util.LinkedList;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

/**
 * pymini 安卓 IDE：WebView 里跑 Pyodide（CPython/WASM）+ 我们的 pymini 解释器。
 *
 * 这个 Activity 只做三件事：
 * 1. 用 https://appassets.pymini.local 把 assets 提供给 WebView（file:// 下 fetch 不了 wasm）
 * 2. 通过 JS 接口提供系统文件选择/保存（导入导出）
 * 3. 收集 console 日志，方便排查
 */
public class MainActivity extends Activity {
    private static final String TAG = "pymini";
    private static final String HOST = "appassets.pymini.local";
    private static final int REQ_OPEN = 1001;
    private static final int REQ_SAVE = 1002;

    private WebView web;
    private String pendingOpenId;
    private boolean pendingOpenBinary;
    private String pendingSaveId;
    private String pendingSaveContent;
    private boolean pendingSaveBinary;
    private final LinkedList<String> consoleLog = new LinkedList<>();
    private static final int CONSOLE_LIMIT = 200;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        setContentView(web, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setCacheMode(android.webkit.WebSettings.LOAD_NO_CACHE);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setTextZoom(100);
        settings.setSupportZoom(false);

        WebView.setWebContentsDebuggingEnabled(true);
        web.addJavascriptInterface(new Bridge(), "Android");
        web.setWebViewClient(new AssetClient());
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {
                String line = message.message() + " @" + message.lineNumber();
                Log.i(TAG, line);
                synchronized (consoleLog) {
                    consoleLog.add(line);
                    while (consoleLog.size() > CONSOLE_LIMIT) {
                        consoleLog.removeFirst();
                    }
                }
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

    // ------------------------------------------------------------ 文件导入导出
    private class Bridge {
        @JavascriptInterface
        public void openTextFile(String id) {
            pendingOpenId = id;
            pendingOpenBinary = false;
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("*/*");
            try {
                startActivityForResult(intent, REQ_OPEN);
            } catch (Exception err) {
                callJs("pyminiFileResult", pendingOpenId, null, null);
            }
        }

        @JavascriptInterface
        public void saveTextFile(String id, String name, String content) {
            pendingSaveId = id;
            pendingSaveContent = content == null ? "" : content;
            pendingSaveBinary = false;
            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("text/x-python");
            intent.putExtra(Intent.EXTRA_TITLE, name == null ? "untitled.py" : name);
            try {
                startActivityForResult(intent, REQ_SAVE);
            } catch (Exception err) {
                callJs("pyminiSaveResult", pendingSaveId, "false");
            }
        }

        @JavascriptInterface
        public void openBinaryFile(String id) {
            pendingOpenId = id;
            pendingOpenBinary = true;
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("*/*");
            try {
                startActivityForResult(intent, REQ_OPEN);
            } catch (Exception err) {
                callJs("pyminiBinaryResult", pendingOpenId, null, null);
            }
        }

        @JavascriptInterface
        public void saveBinaryFile(String id, String name, String base64) {
            pendingSaveId = id;
            pendingSaveContent = base64 == null ? "" : base64;
            pendingSaveBinary = true;
            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("application/zip");
            intent.putExtra(Intent.EXTRA_TITLE, name == null ? "pymini-project.zip" : name);
            try {
                startActivityForResult(intent, REQ_SAVE);
            } catch (Exception err) {
                callJs("pyminiSaveResult", pendingSaveId, "false");
            }
        }

        @JavascriptInterface
        public boolean hasStorageAccess() {
            if (Build.VERSION.SDK_INT >= 30) {
                return isExternalStorageManager();
            }
            return checkSelfPermission(android.Manifest.permission.READ_EXTERNAL_STORAGE)
                    == android.content.pm.PackageManager.PERMISSION_GRANTED;
        }

        @JavascriptInterface
        public void requestStorageAccess() {
            runOnUiThread(() -> {
                try {
                    if (Build.VERSION.SDK_INT >= 30) {
                        Intent intent = new Intent(
                                "android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION");
                        intent.setData(Uri.parse("package:" + getPackageName()));
                        startActivity(intent);
                    } else {
                        requestPermissions(new String[]{
                                android.Manifest.permission.READ_EXTERNAL_STORAGE,
                                android.Manifest.permission.WRITE_EXTERNAL_STORAGE}, 7);
                    }
                } catch (Exception err) {
                    toast("无法打开授权页：" + err.getMessage());
                }
            });
        }

        @JavascriptInterface
        public String listExternal(String path) {
            File root = new File(path == null || path.isEmpty()
                    ? Environment.getExternalStorageDirectory().getAbsolutePath() : path);
            JSONArray items = new JSONArray();
            File[] children = root.listFiles();
            if (children == null) {
                return items.toString();
            }
            java.util.Arrays.sort(children, (a, b) -> {
                if (a.isDirectory() != b.isDirectory()) {
                    return a.isDirectory() ? -1 : 1;
                }
                return a.getName().compareToIgnoreCase(b.getName());
            });
            for (File child : children) {
                if (child.getName().startsWith(".")) {
                    continue;
                }
                try {
                    JSONObject item = new JSONObject();
                    item.put("name", child.getName());
                    item.put("path", child.getAbsolutePath());
                    item.put("dir", child.isDirectory());
                    item.put("size", child.length());
                    items.put(item);
                } catch (JSONException ignored) {
                    // 跳过异常项
                }
            }
            return items.toString();
        }

        @JavascriptInterface
        public String readExternal(String path) {
            try {
                File file = new File(path);
                if (!file.isFile() || file.length() > 4 * 1024 * 1024) {
                    return null;
                }
                byte[] data = new byte[(int) file.length()];
                try (java.io.FileInputStream stream = new java.io.FileInputStream(file)) {
                    int read = 0;
                    while (read < data.length) {
                        int count = stream.read(data, read, data.length - read);
                        if (count < 0) {
                            break;
                        }
                        read += count;
                    }
                }
                return new String(data, StandardCharsets.UTF_8);
            } catch (Exception err) {
                return null;
            }
        }

        @JavascriptInterface
        public boolean writeExternal(String path, String content) {
            try {
                File file = new File(path);
                File parent = file.getParentFile();
                if (parent != null && !parent.exists() && !parent.mkdirs()) {
                    return false;
                }
                try (java.io.FileOutputStream stream = new java.io.FileOutputStream(file)) {
                    stream.write((content == null ? "" : content).getBytes(StandardCharsets.UTF_8));
                }
                return true;
            } catch (Exception err) {
                return false;
            }
        }

        @JavascriptInterface
        public String diagnostics() {
            try {
                JSONObject data = new JSONObject();
                data.put("package", getPackageName());
                String versionName = "unknown";
                try {
                    versionName = getPackageManager()
                            .getPackageInfo(getPackageName(), 0).versionName;
                } catch (Exception ignored) {
                    // 拿不到就用 unknown
                }
                data.put("version", versionName);
                data.put("android", Build.VERSION.RELEASE);
                data.put("sdk", Build.VERSION.SDK_INT);
                data.put("device", Build.MANUFACTURER + " " + Build.MODEL);
                data.put("webview", WebSettings.getDefaultUserAgent(MainActivity.this));
                data.put("storageAccess", hasStorageAccess());
                JSONArray logs = new JSONArray();
                synchronized (consoleLog) {
                    for (String line : consoleLog) {
                        logs.put(line);
                    }
                }
                data.put("console", logs);
                return data.toString();
            } catch (Exception err) {
                return "{\"error\":\"" + err.getMessage() + "\"}";
            }
        }

        @JavascriptInterface
        public String compileJava(String className, String source) {
            return new JavaBuilder(MainActivity.this).compile(className, source);
        }

        @JavascriptInterface
        public String buildJavaApk(String appName, String source) {
            return new JavaBuilder(MainActivity.this).buildTestApk(appName, source);
        }

        @JavascriptInterface
        public String buildApk(String appName, String versionName, String filesJson, String iconBase64) {
            return new JavaBuilder(MainActivity.this).buildApk(appName, versionName, filesJson, iconBase64);
        }

        @JavascriptInterface
        public String installLastApk() {
            String path = JavaBuilder.lastApk();
            if (path == null) {
                return "还没有生成 APK";
            }
            try {
                installPackage(new File(path));
                return "已交给系统安装器";
            } catch (Exception err) {
                return "安装失败：" + err;
            }
        }

        @JavascriptInterface
        public String appVersion() {
            return versionName();
        }

        @JavascriptInterface
        public void checkUpdate(String repo) {
            new Thread(() -> {
                try {
                    URL url = new URL("https://api.github.com/repos/" + repo + "/releases/latest");
                    HttpURLConnection connection = (HttpURLConnection) url.openConnection();
                    connection.setRequestProperty("Accept", "application/vnd.github+json");
                    connection.setRequestProperty("User-Agent", "pymini-android");
                    connection.setConnectTimeout(15000);
                    connection.setReadTimeout(15000);
                    java.io.InputStream stream = connection.getInputStream();
                    ByteArrayOutputStream buffer = new ByteArrayOutputStream();
                    byte[] chunk = new byte[8192];
                    int count;
                    while ((count = stream.read(chunk)) > 0) {
                        buffer.write(chunk, 0, count);
                    }
                    stream.close();
                    JSONObject data = new JSONObject(buffer.toString("UTF-8"));
                    JSONObject result = new JSONObject();
                    result.put("tag", data.optString("tag_name"));
                    result.put("name", data.optString("name"));
                    result.put("notes", data.optString("body"));
                    result.put("current", versionName());
                    String apkUrl = "";
                    JSONArray assets = data.optJSONArray("assets");
                    if (assets != null) {
                        for (int index = 0; index < assets.length(); index += 1) {
                            JSONObject asset = assets.optJSONObject(index);
                            if (asset == null) {
                                continue;
                            }
                            String name = asset.optString("name");
                            if (name.endsWith(".apk")) {
                                apkUrl = asset.optString("browser_download_url");
                                break;
                            }
                        }
                    }
                    result.put("apk", apkUrl);
                    JSONArray mirrors = new JSONArray();
                    mirrors.put("https://raw.githubusercontent.com/qqdnnb/pymini/apk-dist/pymini-android.apk");
                    if (!apkUrl.isEmpty()) {
                        mirrors.put("https://ghproxy.net/" + apkUrl);
                        mirrors.put(apkUrl);
                    }
                    result.put("mirrors", mirrors);
                    callJsRaw("window.pyminiUpdateInfo(" + JSONObject.quote(result.toString()) + ")");
                } catch (Exception err) {
                    callJsRaw("window.pyminiUpdateError(" + JSONObject.quote(String.valueOf(err)) + ")");
                }
            }).start();
        }

        @JavascriptInterface
        public void installUpdate(String urlsJson) {
            new Thread(() -> {
                File target = new File(getCacheDir(), "pymini-update.apk");
                try {
                    JSONArray urls;
                    try {
                        urls = new JSONArray(urlsJson);
                    } catch (Exception err) {
                        urls = new JSONArray();
                        urls.put(urlsJson);
                    }
                    Exception lastError = null;
                    boolean downloaded = false;
                    for (int index = 0; index < urls.length() && !downloaded; index += 1) {
                        String candidate = urls.optString(index);
                        if (candidate == null || candidate.isEmpty()) {
                            continue;
                        }
                        try {
                            downloadTo(candidate, target);
                            downloaded = true;
                        } catch (Exception err) {
                            lastError = err;
                            callJsRaw("window.pyminiUpdateProgress(" + JSONObject.quote(
                                    "源 " + (index + 1) + " 失败，换下一个") + ")");
                        }
                    }
                    if (!downloaded) {
                        throw lastError != null ? lastError : new Exception("没有可用的下载源");
                    }
                    installPackage(target);
                } catch (Exception err) {
                    callJsRaw("window.pyminiUpdateInstallResult(" + JSONObject.quote(String.valueOf(err)) + ")");
                }
            }).start();
        }

        private void downloadTo(String source, File target) throws Exception {
            URL url = new URL(source);
            HttpURLConnection connection = (HttpURLConnection) url.openConnection();
            connection.setConnectTimeout(15000);
            connection.setReadTimeout(30000);
            connection.setInstanceFollowRedirects(true);
            connection.setRequestProperty("User-Agent", "pymini-android");
            int total = connection.getContentLength();
            try (java.io.InputStream input = new BufferedInputStream(connection.getInputStream());
                 FileOutputStream output = new FileOutputStream(target)) {
                byte[] chunk = new byte[32768];
                int count;
                long written = 0;
                int lastPercent = -10;
                while ((count = input.read(chunk)) > 0) {
                    output.write(chunk, 0, count);
                    written += count;
                    if (total > 0) {
                        int percent = (int) (written * 100 / total);
                        if (percent >= lastPercent + 5) {
                            lastPercent = percent;
                            callJsRaw("window.pyminiUpdateProgress(" + JSONObject.quote(
                                    percent + "%") + ")");
                        }
                    }
                }
                callJsRaw("window.pyminiUpdateProgress(" + JSONObject.quote("100%") + ")");
            }
        }

        @JavascriptInterface
        public void toast(String message) {
            runOnUiThread(() -> Toast.makeText(MainActivity.this, message, Toast.LENGTH_SHORT).show());
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_OPEN) {
            String id = pendingOpenId;
            boolean binaryOpen = pendingOpenBinary;
            pendingOpenId = null;
            pendingOpenBinary = false;
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                Uri uri = data.getData();
                try {
                    String name = displayName(uri);
                    if (binaryOpen) {
                        String base64 = Base64.encodeToString(readBytes(uri), Base64.NO_WRAP);
                        callJs("pyminiBinaryResult", id, name, base64);
                    } else {
                        String content = readText(uri);
                        callJs("pyminiFileResult", id, name, content);
                    }
                } catch (Exception err) {
                    Log.w(TAG, "读取文件失败", err);
                    callJs("pyminiFileResult", id, null, null);
                    toast("读取文件失败：" + err.getMessage());
                }
            } else if (binaryOpen) {
                callJs("pyminiBinaryResult", id, null, null);
            } else {
                callJs("pyminiFileResult", id, null, null);
            }
            return;
        }
        if (requestCode == REQ_SAVE) {
            String id = pendingSaveId;
            String content = pendingSaveContent;
            pendingSaveId = null;
            pendingSaveContent = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                try {
                    if (pendingSaveBinary) {
                        writeBytes(data.getData(), Base64.decode(content, Base64.DEFAULT));
                    } else {
                        writeText(data.getData(), content);
                    }
                    callJs("pyminiSaveResult", id, "true");
                    toast("已保存到文件");
                } catch (Exception err) {
                    Log.w(TAG, "写入文件失败", err);
                    callJs("pyminiSaveResult", id, "false");
                    toast("保存失败：" + err.getMessage());
                }
            } else {
                callJs("pyminiSaveResult", id, "false");
            }
        }
    }

    private String versionName() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (Exception err) {
            return "unknown";
        }
    }

    private void callJsRaw(String script) {
        runOnUiThread(() -> web.evaluateJavascript(script, null));
    }

    private void installPackage(File apk) throws Exception {
        PackageInstaller installer = getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams params = new PackageInstaller.SessionParams(
                PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        params.setAppPackageName(getPackageName());
        int sessionId = installer.createSession(params);
        PackageInstaller.Session session = installer.openSession(sessionId);
        try (java.io.InputStream input = new java.io.FileInputStream(apk);
             java.io.OutputStream output = session.openWrite("base.apk", 0, apk.length())) {
            byte[] chunk = new byte[16384];
            int count;
            while ((count = input.read(chunk)) > 0) {
                output.write(chunk, 0, count);
            }
            session.fsync(output);
        }

        String action = getPackageName() + ".INSTALL_RESULT";
        BroadcastReceiver receiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context context, Intent intent) {
                try {
                    unregisterReceiver(this);
                } catch (Exception ignored) {
                    // 已经注销
                }
                int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS,
                        PackageInstaller.STATUS_FAILURE);
                callJsRaw("window.pyminiUpdateInstallResult(" + JSONObject.quote(
                        status == PackageInstaller.STATUS_SUCCESS
                                ? "0" : String.valueOf(status)) + ")");
            }
        };
        registerReceiver(receiver, new IntentFilter(action));
        Intent intent = new Intent(action).setPackage(getPackageName());
        int flags = 0x08000000 | 0x02000000;  // FLAG_UPDATE_CURRENT | FLAG_MUTABLE
        PendingIntent pending = PendingIntent.getBroadcast(this, 1, intent, flags);
        session.commit(pending.getIntentSender());
        session.close();
    }

    private static boolean isExternalStorageManager() {
        try {
            Object result = Class.forName("android.os.Environment")
                    .getMethod("isExternalStorageManager")
                    .invoke(null);
            return Boolean.TRUE.equals(result);
        } catch (Exception err) {
            return false;
        }
    }

    private String readText(Uri uri) throws IOException {
        try (InputStream stream = getContentResolver().openInputStream(uri)) {
            if (stream == null) {
                throw new IOException("无法打开文件");
            }
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            byte[] chunk = new byte[8192];
            int count;
            while ((count = stream.read(chunk)) > 0) {
                buffer.write(chunk, 0, count);
            }
            String text = buffer.toString(StandardCharsets.UTF_8.name());
            if (text.startsWith("\ufeff")) {
                text = text.substring(1);
            }
            return text;
        }
    }

    private byte[] readBytes(Uri uri) throws IOException {
        try (InputStream stream = getContentResolver().openInputStream(uri)) {
            if (stream == null) {
                throw new IOException("无法打开文件");
            }
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            byte[] chunk = new byte[8192];
            int count;
            while ((count = stream.read(chunk)) > 0) {
                buffer.write(chunk, 0, count);
            }
            return buffer.toByteArray();
        }
    }

    private void writeBytes(Uri uri, byte[] data) throws IOException {
        try (OutputStream stream = getContentResolver().openOutputStream(uri, "wt")) {
            if (stream == null) {
                throw new IOException("无法写入文件");
            }
            stream.write(data);
            stream.flush();
        }
    }

    private void writeText(Uri uri, String content) throws IOException {
        try (OutputStream stream = getContentResolver().openOutputStream(uri, "wt")) {
            if (stream == null) {
                throw new IOException("无法写入文件");
            }
            stream.write(content.getBytes(StandardCharsets.UTF_8));
            stream.flush();
        }
    }

    private String displayName(Uri uri) {
        String name = "imported.py";
        try (Cursor cursor = getContentResolver().query(uri, null, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                int index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (index >= 0) {
                    name = cursor.getString(index);
                }
            }
        } catch (Exception ignored) {
            // 用默认名字
        }
        return name;
    }

    private void toast(String message) {
        runOnUiThread(() -> Toast.makeText(this, message, Toast.LENGTH_SHORT).show());
    }

    private void callJs(String function, String id, String name, String content) {
        final String script = "window." + function + "("
                + JSONObject.quote(id == null ? "" : id) + ", "
                + (name == null ? "null" : JSONObject.quote(name)) + ", "
                + (content == null ? "null" : JSONObject.quote(content)) + ")";
        runOnUiThread(() -> web.evaluateJavascript(script, null));
    }

    private void callJs(String function, String id, String value) {
        final String script = "window." + function + "("
                + JSONObject.quote(id == null ? "" : id) + ", "
                + ("true".equals(value) ? "true" : "false") + ")";
        runOnUiThread(() -> web.evaluateJavascript(script, null));
    }

    // ------------------------------------------------------------ 资产拦截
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
            mime.put("ttf", "font/ttf");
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
                        new java.io.ByteArrayInputStream(("missing: " + path)
                                .getBytes(StandardCharsets.UTF_8)));
            }
        }
    }
}
