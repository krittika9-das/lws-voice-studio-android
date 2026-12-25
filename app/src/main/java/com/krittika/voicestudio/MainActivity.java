package com.krittika.voicestudio;

import android.app.Activity;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Log;
import android.webkit.ConsoleMessage;
import android.webkit.DownloadListener;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import com.chaquo.python.Python;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final String TAG = "KrittikaVoiceStudio";
    private static final int FILE_CHOOSER_REQUEST = 1;
    private static final int STORAGE_PERMISSION_REQUEST = 2;

    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private final ExecutorService executor = Executors.newCachedThreadPool();
    private volatile int serverPort = -1;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        if (Build.VERSION.SDK_INT <= 28 &&
                checkSelfPermission(android.Manifest.permission.WRITE_EXTERNAL_STORAGE)
                        != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{android.Manifest.permission.WRITE_EXTERNAL_STORAGE},
                    STORAGE_PERMISSION_REQUEST);
        }

        copyAssets();

        webView = new WebView(this);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setJavaScriptCanOpenWindowsAutomatically(true);
        settings.setSupportMultipleWindows(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        webView.addJavascriptInterface(new KrittikaNative(), "KrittikaNative");
        setContentView(webView);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return openExternally(request.getUrl());
            }

            @Override
            @SuppressWarnings("deprecation")
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return openExternally(Uri.parse(url));
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                if (filePathCallback != null) {
                    filePathCallback.onReceiveValue(null);
                }
                filePathCallback = callback;
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                try {
                    startActivityForResult(intent, FILE_CHOOSER_REQUEST);
                    return true;
                } catch (Exception e) {
                    Log.e(TAG, "file chooser failed", e);
                    filePathCallback = null;
                    callback.onReceiveValue(null);
                    Toast.makeText(MainActivity.this,
                            "ফাইল পিকার খোলা যায়নি", Toast.LENGTH_SHORT).show();
                    return true;
                }
            }

            @Override
            public boolean onCreateWindow(WebView view, boolean isDialog,
                                          boolean isUserGesture, android.os.Message resultMsg) {
                // target="_blank" links (e.g. "Manage API keys") come here:
                // capture the URL and open it in the phone's default browser.
                if (resultMsg == null || !(resultMsg.obj instanceof WebView.WebViewTransport)) {
                    return false;
                }
                WebView helper = new WebView(MainActivity.this);
                helper.setWebViewClient(new WebViewClient() {
                    @Override
                    public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest request) {
                        Uri uri = request.getUrl();
                        v.post(v::destroy);
                        if (!openExternally(uri) && uri != null && webView != null) {
                            runOnUiThread(() -> webView.loadUrl(uri.toString()));
                        }
                        return true;
                    }
                });
                WebView.WebViewTransport transport = (WebView.WebViewTransport) resultMsg.obj;
                transport.setWebView(helper);
                resultMsg.sendToTarget();
                return true;
            }

            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {
                Log.d(TAG, "JS: " + message.message());
                return true;
            }
        });

        webView.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent, String contentDisposition,
                                        String mimeType, long contentLength) {
                saveDownload(url, mimeType);
            }
        });

        // Show a branded loading screen until the local Python server is up.
        webView.loadDataWithBaseURL(null,
                "<html><head><meta name='viewport' content='width=device-width,initial-scale=1'>" +
                        "<style>body{margin:0;height:100vh;display:flex;flex-direction:column;" +
                        "align-items:center;justify-content:center;font-family:sans-serif;" +
                        "background:linear-gradient(160deg,#ffa726,#e65100 55%,#7b1e0a);color:#fff}" +
                        ".m{font-size:78px;line-height:1;margin-bottom:12px;color:#ffe49c;" +
                        "text-shadow:0 4px 18px rgba(70,14,0,.45)}.t{font-size:24px;font-weight:800}" +
                        ".s{margin-top:8px;opacity:.9;font-size:15px;color:#ffe9c4}</style></head>" +
                        "<body><div class='m'>ॐ</div><div class='t'>Krittika Voice Studio</div>" +
                        "<div class='s'>भारतीय स्वर · Indian &amp; Hindu Voice Studio</div></body></html>",
                "text/html", "utf-8", null);

        // Start Python + the local server off the UI thread so the app
        // stays responsive (ChaquoPy startup can take a few seconds).
        new Thread(() -> {
            try {
                int port = Python.getInstance().getModule("main").callAttr("start").toInt();
                serverPort = port;
                runOnUiThread(() -> webView.loadUrl("http://127.0.0.1:" + port));
            } catch (Throwable t) {
                Log.e(TAG, "Python start failed", t);
                runOnUiThread(() -> {
                    String msg = android.text.TextUtils.htmlEncode(String.valueOf(t));
                    webView.loadDataWithBaseURL(null,
                            "<html><body style='font-family:sans-serif;padding:24px'>" +
                                    "<h3>Krittika Voice Studio could not start</h3>" +
                                    "<pre style='white-space:pre-wrap'>" + msg + "</pre>" +
                                    "</body></html>",
                            "text/html", "utf-8", null);
                });
            }
        }, "lws-python-start").start();
    }


    /** JS bridge: native Android share sheet for generated MP3 / SRT files. */
    private class KrittikaNative {
        @JavascriptInterface
        public void share(String url, String filename) {
            runOnUiThread(() -> {
                try {
                    shareFile(url);
                } catch (Exception e) {
                    Log.e(TAG, "share failed", e);
                    Toast.makeText(MainActivity.this, "শেয়ার করা যায়নি", Toast.LENGTH_SHORT).show();
                }
            });
        }
    }

    private static final java.util.regex.Pattern SHARE_URL = java.util.regex.Pattern.compile(
            "^/output/(voice_[A-Za-z0-9_\\-]+\\.(?:mp3|srt))$");

    private void shareFile(String url) throws Exception {
        String path = Uri.parse(url == null ? "" : url).getPath();
        java.util.regex.Matcher m = SHARE_URL.matcher(path == null ? "" : path);
        if (!m.matches()) throw new Exception("Invalid share url");
        String name = m.group(1);
        File src = new File(new File(getFilesDir(), "KrittikaStudio/output"), name);
        if (!src.isFile()) {
            Toast.makeText(this, "ফাইলটি পাওয়া যায়নি।", Toast.LENGTH_SHORT).show();
            return;
        }
        File dir = new File(getCacheDir(), "share");
        if (!dir.exists() && !dir.mkdirs()) throw new Exception("share cache dir");
        File[] old = dir.listFiles();
        if (old != null) {
            for (File f : old) {
                if (!f.getName().equals(name)) f.delete();
            }
        }
        File dst = new File(dir, name);
        try (InputStream in = new java.io.FileInputStream(src);
             OutputStream out = new FileOutputStream(dst)) {
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
        }
        Uri contentUri = ShareProvider.getUriForFile(name);
        String mime = guessMime(name);
        Intent send = new Intent(Intent.ACTION_SEND);
        send.setType("application/x-subrip".equals(mime) ? "text/plain" : mime);
        send.putExtra(Intent.EXTRA_STREAM, contentUri);
        send.putExtra(Intent.EXTRA_SUBJECT, name);
        send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        Intent chooser = Intent.createChooser(send, "শেয়ার করুন");
        chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivity(chooser);
    }

    /** Localhost stays in the WebView; everything else opens in the phone's browser/apps. */
    private boolean openExternally(Uri uri) {
        if (uri == null) return false;
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (("http".equals(scheme) || "https".equals(scheme))
                && "127.0.0.1".equals(host)
                && uri.getPort() == serverPort) {
            // Download links for generated files: save straight to Downloads
            // (the HTML5 `download` attribute is unreliable inside WebView).
            String path = uri.getPath();
            if (path != null && isMediaFile(path)) {
                saveDownload(uri.toString(), null);
                return true;
            }
            return false;
        }
        if (!"http".equals(scheme) && !"https".equals(scheme)) {
            // Block unexpected schemes inside the WebView.
            return true;
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (Exception e) {
            Toast.makeText(this, "কোনো ব্রাউজার পাওয়া যায়নি", Toast.LENGTH_SHORT).show();
        }
        return true;
    }

    private static boolean isMediaFile(String path) {
        String p = path.toLowerCase(java.util.Locale.ROOT);
        return p.endsWith(".mp3") || p.endsWith(".srt") || p.endsWith(".wav")
                || p.endsWith(".m4a") || p.endsWith(".ogg");
    }

    private static String guessMime(String filename) {
        String f = filename.toLowerCase(java.util.Locale.ROOT);
        if (f.endsWith(".mp3")) return "audio/mpeg";
        if (f.endsWith(".wav")) return "audio/wav";
        if (f.endsWith(".m4a")) return "audio/mp4";
        if (f.endsWith(".ogg")) return "audio/ogg";
        if (f.endsWith(".srt")) return "application/x-subrip";
        return "application/octet-stream";
    }

    private void copyAssets() {
        copyAsset("silence_500.mp3", new File(getFilesDir(), "assets/silence_500.mp3"));
        copyAsset("silence_1000.mp3", new File(getFilesDir(), "assets/silence_1000.mp3"));
        copyAsset("silence_2000.mp3", new File(getFilesDir(), "assets/silence_2000.mp3"));
        copyAsset("silence_3000.mp3", new File(getFilesDir(), "assets/silence_3000.mp3"));
        copyAsset("profile.jpg", new File(getFilesDir(), "assets/profile.jpg"));
        copyAsset("music/bansuri.mp3", new File(getFilesDir(), "assets/music/bansuri.mp3"));
        copyAsset("music/temple.mp3", new File(getFilesDir(), "assets/music/temple.mp3"));

        // ffmpeg is shipped as lib/arm64-v8a/libffmpeg.so and extracted to
        // nativeLibraryDir, because Android 10+ refuses to execute binaries
        // from the writable app home directory (files/bin/ffmpeg -> EACCES).
        try {
            File marker = new File(getFilesDir(), "native_lib_dir.txt");
            try (FileOutputStream out = new FileOutputStream(marker)) {
                out.write(getApplicationInfo().nativeLibraryDir.getBytes("UTF-8"));
            }
        } catch (Exception e) {
            Log.e(TAG, "could not write native_lib_dir.txt", e);
        }
        // Remove the old, non-executable copy left by earlier versions.
        new File(getFilesDir(), "bin/ffmpeg").delete();
    }

    private void copyAsset(String asset, File target) {
        try {
            File parent = target.getParentFile();
            if (parent != null && !parent.exists()) parent.mkdirs();
            try (InputStream input = getAssets().open(asset);
                 OutputStream output = new FileOutputStream(target)) {
                byte[] buffer = new byte[8192];
                int read;
                while ((read = input.read(buffer)) != -1) output.write(buffer, 0, read);
            }
        } catch (Exception e) {
            Log.e(TAG, "copyAsset failed: " + asset, e);
        }
    }

    private void saveDownload(String url, String mimeType) {
        executor.execute(() -> {
            try {
                String filename = Uri.parse(url).getLastPathSegment();
                if (filename == null || filename.isEmpty()) filename = "audio.mp3";
                String mime = (mimeType == null || mimeType.isEmpty()
                        || "application/octet-stream".equals(mimeType))
                        ? guessMime(filename) : mimeType;
                byte[] bytes = fetchBytes(url);
                if (bytes == null) return;
                saveToDownloads(filename, mime, bytes);
                final String name = filename;
                runOnUiThread(() -> Toast.makeText(this,
                        "সেভ হয়েছে: Downloads/KrittikaVoiceStudio/" + name,
                        Toast.LENGTH_LONG).show());
            } catch (Exception e) {
                Log.e(TAG, "download failed", e);
                runOnUiThread(() -> Toast.makeText(this, "ডাউনলোড ব্যর্থ", Toast.LENGTH_LONG).show());
            }
        });
    }

    private byte[] fetchBytes(String url) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
        conn.setConnectTimeout(10000);
        conn.setReadTimeout(120000);
        try (InputStream input = conn.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int read;
            while ((read = input.read(buffer)) != -1) out.write(buffer, 0, read);
            return out.toByteArray();
        } finally {
            conn.disconnect();
        }
    }

    private void saveToDownloads(String filename, String mimeType, byte[] bytes) throws Exception {
        String display = sanitize(filename);
        if (Build.VERSION.SDK_INT >= 29) {
            ContentValues values = new ContentValues();
            values.put(MediaStore.Downloads.DISPLAY_NAME, display);
            values.put(MediaStore.Downloads.MIME_TYPE,
                    mimeType == null ? "application/octet-stream" : mimeType);
            values.put(MediaStore.Downloads.RELATIVE_PATH,
                    Environment.DIRECTORY_DOWNLOADS + "/KrittikaVoiceStudio");
            Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
            if (uri == null) throw new Exception("MediaStore insert failed");
            try (OutputStream output = getContentResolver().openOutputStream(uri)) {
                output.write(bytes);
            }
        } else {
            File dir = new File(Environment.getExternalStoragePublicDirectory(
                    Environment.DIRECTORY_DOWNLOADS), "KrittikaVoiceStudio");
            if (!dir.exists() && !dir.mkdirs()) throw new Exception("mkdir failed");
            try (FileOutputStream output = new FileOutputStream(new File(dir, display))) {
                output.write(bytes);
            }
        }
    }

    private String sanitize(String name) {
        String cleaned = name.replaceAll("[^A-Za-z0-9._-]", "_");
        return cleaned.isEmpty() ? "audio.mp3" : cleaned;
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == FILE_CHOOSER_REQUEST) {
            if (filePathCallback != null) {
                Uri[] results = null;
                if (resultCode == RESULT_OK && data != null) {
                    if (data.getClipData() != null && data.getClipData().getItemCount() > 0) {
                        int n = data.getClipData().getItemCount();
                        results = new Uri[n];
                        for (int i = 0; i < n; i++) {
                            results[i] = data.getClipData().getItemAt(i).getUri();
                        }
                    } else if (data.getData() != null) {
                        results = new Uri[]{data.getData()};
                    }
                }
                filePathCallback.onReceiveValue(results);
                filePathCallback = null;
            }
        } else {
            super.onActivityResult(requestCode, resultCode, data);
        }
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            moveTaskToBack(true);
        }
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.destroy();
        }
        super.onDestroy();
    }
}
