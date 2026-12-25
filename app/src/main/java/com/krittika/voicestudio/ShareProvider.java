package com.krittika.voicestudio;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * Serves generated voice files (copied to cache/share) to whichever app the
 * user picks in the Android share sheet. Not exported; access is granted per
 * share intent through FLAG_GRANT_READ_URI_PERMISSION.
 */
public class ShareProvider extends ContentProvider {
    public static final String AUTHORITY = "com.krittika.voicestudio.share";
    private static final Pattern NAME =
            Pattern.compile("^voice_[A-Za-z0-9_\\-]+\\.(?:mp3|srt)$");

    public static Uri getUriForFile(String name) {
        return Uri.parse("content://" + AUTHORITY + "/" + Uri.encode(name));
    }

    private File resolve(Uri uri) throws FileNotFoundException {
        String name = (uri == null || uri.getLastPathSegment() == null)
                ? "" : uri.getLastPathSegment();
        if (!NAME.matcher(name).matches()) {
            throw new FileNotFoundException("Invalid share name");
        }
        File dir = new File(getContext().getCacheDir(), "share");
        File f = new File(dir, name);
        if (!f.isFile()) throw new FileNotFoundException(name);
        return f;
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public String getType(Uri uri) {
        String name = (uri == null || uri.getLastPathSegment() == null)
                ? "" : uri.getLastPathSegment();
        return name.toLowerCase(Locale.ROOT).endsWith(".srt") ? "text/plain" : "audio/mpeg";
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection,
                        String[] selectionArgs, String sortOrder) {
        try {
            File f = resolve(uri);
            String[] cols = projection == null
                    ? new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE}
                    : projection;
            MatrixCursor cursor = new MatrixCursor(cols, 1);
            Object[] row = new Object[cols.length];
            for (int i = 0; i < cols.length; i++) {
                if (OpenableColumns.DISPLAY_NAME.equals(cols[i])) {
                    row[i] = f.getName();
                } else if (OpenableColumns.SIZE.equals(cols[i])) {
                    row[i] = f.length();
                } else {
                    row[i] = null;
                }
            }
            cursor.addRow(row);
            return cursor;
        } catch (FileNotFoundException e) {
            return null;
        }
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (mode != null && mode.contains("w")) {
            throw new FileNotFoundException("Share files are read-only");
        }
        return ParcelFileDescriptor.open(resolve(uri), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        throw new UnsupportedOperationException("Read-only provider");
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        throw new UnsupportedOperationException("Read-only provider");
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        throw new UnsupportedOperationException("Read-only provider");
    }
}
