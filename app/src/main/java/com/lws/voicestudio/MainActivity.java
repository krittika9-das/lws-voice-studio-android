package com.lws.voicestudio;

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
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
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
    private static final String TAG = "LWSVoiceStudio";
    private static final int FILE_CHOOSER_REQUEST = 1;
    private static final int STORAGE_PERMISSION_REQUEST = 2;

    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private final ExecutorService executor = Executors.newCachedThreadPool();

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
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        setContentView(webView);

        webView.setWebViewClient(new WebViewClient());

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                filePathCallback = callback;
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                startActivityForResult(intent, FILE_CHOOSER_REQUEST);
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

        int port = Python.getInstance().getModule("main").callAttr("start").toInt();
        webView.loadUrl("http://127.0.0.1:" + port);
    }

    private void copyAssets() {
        copyAsset("silence_500.mp3", new File(getFilesDir(), "assets/silence_500.mp3"));
        copyAsset("silence_1000.mp3", new File(getFilesDir(), "assets/silence_1000.mp3"));
        copyAsset("silence_2000.mp3", new File(getFilesDir(), "assets/silence_2000.mp3"));
        copyAsset("silence_3000.mp3", new File(getFilesDir(), "assets/silence_3000.mp3"));
        copyAsset("profile.jpg", new File(getFilesDir(), "assets/profile.jpg"));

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
                byte[] bytes = fetchBytes(url);
                if (bytes == null) return;
                saveToDownloads(filename, mimeType, bytes);
                final String name = filename;
                runOnUiThread(() -> Toast.makeText(this,
                        "সেভ হয়েছে: Downloads/LWSVoiceStudio/" + name,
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
                    Environment.DIRECTORY_DOWNLOADS + "/LWSVoiceStudio");
            Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
            if (uri == null) throw new Exception("MediaStore insert failed");
            try (OutputStream output = getContentResolver().openOutputStream(uri)) {
                output.write(bytes);
            }
        } else {
            File dir = new File(Environment.getExternalStoragePublicDirectory(
                    Environment.DIRECTORY_DOWNLOADS), "LWSVoiceStudio");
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
                filePathCallback.onReceiveValue(
                        resultCode == RESULT_OK && data != null ? new Uri[]{data.getData()} : null);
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
