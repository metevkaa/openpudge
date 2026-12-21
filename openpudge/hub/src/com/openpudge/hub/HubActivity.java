package com.openpudge.hub;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.CompoundButton;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

/**
 * OpenPudge hub / launcher activity.
 * Lets the player toggle Hard Mode, manage plugins (.opdp patch packs),
 * download the AI plugin guide, and launch the game with the prepared OBB.
 */
public class HubActivity extends Activity {

    private static final String GAME_ACTIVITY = "com.epicgames.unreal.GameActivity";
    private static final String PREFS = "openpudge";
    private static final String KEY_HARD = "hard_mode";
    private static final String KEY_PREFIX = "plugin_";

    private static final int COL_BG = 0xFF0E1116;
    private static final int COL_CARD = 0xFF171C24;
    private static final int COL_CARD2 = 0xFF1F2630;
    private static final int COL_ACCENT = 0xFFD64B4B;
    private static final int COL_ACCENT_DARK = 0xFF8F2E2E;
    private static final int COL_TEXT = 0xFFF2F4F7;
    private static final int COL_MUTED = 0xFF9AA4B2;
    private static final int COL_OK = 0xFF4CAF7A;

    private SharedPreferences prefs;
    private LinearLayout pluginList;
    private TextView statusView;
    private CheckBox hardModeBox;
    private Button playButton;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private static final int REQ_IMPORT = 4001;

    // ------------------------------------------------------------------
    // Plugin model
    // ------------------------------------------------------------------
    static class Plugin {
        String id;
        String name;
        String version;
        String author;
        String description;
        String fileName;   // null for built-in asset plugin
        boolean builtin;
        boolean enabled;
        JSONArray patches;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        ensurePluginDir();
        copyBuiltinPlugins();
        buildUi();
        refreshPlugins();
    }

    private File pluginDir() {
        File d = new File(getFilesDir(), "plugins");
        if (!d.exists()) d.mkdirs();
        return d;
    }

    private File obbDir() {
        File d = new File(getFilesDir(), "openpudge");
        if (!d.exists()) d.mkdirs();
        return d;
    }

    private void ensurePluginDir() {
        pluginDir();
        obbDir();
    }

    private void copyBuiltinPlugins() {
        // Built-in plugins live in assets/openpudge/plugins/*.opdp.
        // They are read directly from assets; only user plugins are copied here.
    }

    // ------------------------------------------------------------------
    // UI helpers
    // ------------------------------------------------------------------
    private int dp(int v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics());
    }

    private GradientDrawable roundRect(int color, int radiusDp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(radiusDp));
        return g;
    }

    private TextView text(String s, int sizeSp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sizeSp);
        t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private LinearLayout card() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setBackground(roundRect(COL_CARD, 16));
        int p = dp(16);
        c.setPadding(p, p, p, p);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = dp(12);
        c.setLayoutParams(lp);
        return c;
    }

    private Button styledButton(String label, int bg, int fg) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextColor(fg);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        b.setAllCaps(false);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setBackground(roundRect(bg, 12));
        b.setPadding(dp(16), dp(12), dp(16), dp(12));
        b.setMinimumHeight(dp(48));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(8);
        b.setLayoutParams(lp);
        return b;
    }

    private void toast(String s) {
        Toast.makeText(this, s, Toast.LENGTH_LONG).show();
    }

    // ------------------------------------------------------------------
    // UI construction
    // ------------------------------------------------------------------
    private void buildUi() {
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(COL_BG);
        scroll.setFillViewport(true);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(16);
        root.setPadding(pad, dp(24), pad, dp(24));
        scroll.addView(root);

        // Header
        TextView title = text("OpenPudge", 32, COL_TEXT, true);
        root.addView(title);
        TextView sub = text("Хаб модов для Pudge Wars 3.2 • UE 5.3", 13, COL_MUTED, false);
        root.addView(sub);
        View spacer = new View(this);
        spacer.setLayoutParams(new LinearLayout.LayoutParams(1, dp(14)));
        root.addView(spacer);

        // Play card
        LinearLayout playCard = card();
        playButton = styledButton("▶  ИГРАТЬ", COL_ACCENT, Color.WHITE);
        playButton.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { startGame(); }
        });
        playCard.addView(playButton);
        statusView = text("", 12, COL_MUTED, false);
        statusView.setPadding(dp(4), dp(8), dp(4), 0);
        playCard.addView(statusView);
        root.addView(playCard);

        // Hard mode card
        LinearLayout hardCard = card();
        TextView hardTitle = text("Хард-мод", 18, COL_TEXT, true);
        hardCard.addView(hardTitle);
        TextView hardDesc = text(
                "Боты стреляют чаще и точнее: пауза 1.2–4 с вместо 3–10 с, " +
                "скорость крюка 2200 вместо 1500, быстрее возврат и анимация. " +
                "Одна жизнь: если бот поймал — уровень загружается заново.",
                13, COL_MUTED, false);
        hardDesc.setPadding(0, dp(4), 0, dp(8));
        hardCard.addView(hardDesc);
        hardModeBox = new CheckBox(this);
        hardModeBox.setText("Включить хард-мод");
        hardModeBox.setTextColor(COL_TEXT);
        hardModeBox.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        hardModeBox.setChecked(prefs.getBoolean(KEY_HARD, false));
        hardModeBox.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
            @Override public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
                prefs.edit().putBoolean(KEY_HARD, isChecked).apply();
                refreshPlugins();
            }
        });
        hardCard.addView(hardModeBox);
        root.addView(hardCard);

        // Plugins card
        LinearLayout pluginsCard = card();
        TextView plTitle = text("Плагины", 18, COL_TEXT, true);
        pluginsCard.addView(plTitle);
        TextView plDesc = text(
                "Плагин — это файл .opdp (JSON) с набором патчей байтов игровых данных. " +
                "Скачай гайд, передай его ИИ — и он сделает плагин под твою идею.",
                13, COL_MUTED, false);
        plDesc.setPadding(0, dp(4), 0, dp(8));
        pluginsCard.addView(plDesc);

        pluginList = new LinearLayout(this);
        pluginList.setOrientation(LinearLayout.VERTICAL);
        pluginsCard.addView(pluginList);

        Button importBtn = styledButton("＋  Импорт плагина (.opdp)", COL_CARD2, COL_TEXT);
        importBtn.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { pickPlugin(); }
        });
        pluginsCard.addView(importBtn);

        Button guideBtn = styledButton("📖  Скачать гайд для ИИ", COL_CARD2, COL_TEXT);
        guideBtn.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { saveGuide(); }
        });
        pluginsCard.addView(guideBtn);
        root.addView(pluginsCard);

        // Info / maintenance card
        LinearLayout infoCard = card();
        TextView info = text(
                "OpenPudge — неофициальный мод Pudge Wars. Исходники: папка openpudge в репозитории проекта.\n" +
                "При первом запуске игры OBB (~142 МБ) копируется во внутреннюю память приложения — " +
                "это нужно, чтобы плагины применялись без пересборки APK.",
                12, COL_MUTED, false);
        infoCard.addView(info);
        Button resetBtn = styledButton("Сбросить кэш OBB", COL_CARD2, COL_MUTED);
        resetBtn.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { resetObbCache(); }
        });
        infoCard.addView(resetBtn);
        root.addView(infoCard);

        setContentView(scroll);
    }

    // ------------------------------------------------------------------
    // Plugins loading
    // ------------------------------------------------------------------
    private List<Plugin> loadBuiltinPlugins() {
        List<Plugin> list = new ArrayList<>();
        try {
            String[] names = getAssets().list("openpudge/plugins");
            if (names != null) {
                for (String n : names) {
                    if (!n.endsWith(".opdp")) continue;
                    try {
                        InputStream is = getAssets().open("openpudge/plugins/" + n);
                        ByteArrayOutputStream bos = new ByteArrayOutputStream();
                        byte[] buf = new byte[8192];
                        int r;
                        while ((r = is.read(buf)) > 0) bos.write(buf, 0, r);
                        is.close();
                        Plugin p = parsePlugin(new String(bos.toByteArray(), StandardCharsets.UTF_8), null, true);
                        if (p != null) list.add(p);
                    } catch (Exception ignored) { }
                }
            }
        } catch (IOException ignored) { }
        return list;
    }

    private List<Plugin> loadUserPlugins() {
        List<Plugin> list = new ArrayList<>();
        File[] files = pluginDir().listFiles();
        if (files == null) return list;
        for (File f : files) {
            if (!f.isFile() || !f.getName().endsWith(".opdp")) continue;
            try {
                String s = readText(f);
                Plugin p = parsePlugin(s, f, false);
                if (p != null) list.add(p);
            } catch (Exception ignored) { }
        }
        return list;
    }

    private String readText(File f) throws IOException {
        FileInputStream in = new FileInputStream(f);
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int r;
        while ((r = in.read(buf)) > 0) bos.write(buf, 0, r);
        in.close();
        return new String(bos.toByteArray(), StandardCharsets.UTF_8);
    }

    private Plugin parsePlugin(String json, File file, boolean builtin) {
        try {
            JSONObject o = new JSONObject(json);
            if (!"openpudge-plugin".equals(o.optString("format"))) return null;
            if (o.optInt("format_version", 0) != 1) return null;
            Plugin p = new Plugin();
            p.id = sanitizeId(o.optString("id", ""));
            if (p.id.isEmpty()) return null;
            p.name = o.optString("name", p.id);
            p.version = o.optString("version", "1.0");
            p.author = o.optString("author", "unknown");
            p.description = o.optString("description", "");
            p.patches = o.optJSONArray("patches");
            if (p.patches == null) p.patches = new JSONArray();
            p.fileName = file == null ? null : file.getName();
            p.builtin = builtin;
            if (builtin && "hard_mode".equals(p.id)) {
                p.enabled = prefs.getBoolean(KEY_HARD, false);
            } else {
                p.enabled = prefs.getBoolean(KEY_PREFIX + p.id, true);
            }
            return p;
        } catch (Exception e) {
            return null;
        }
    }

    private String sanitizeId(String s) {
        if (s == null) return "";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-') {
                sb.append(c);
            }
        }
        return sb.toString();
    }

    private List<Plugin> allPlugins() {
        List<Plugin> all = new ArrayList<>(loadBuiltinPlugins());
        all.addAll(loadUserPlugins());
        Collections.sort(all, new Comparator<Plugin>() {
            @Override public int compare(Plugin a, Plugin b) {
                if (a.builtin != b.builtin) return a.builtin ? -1 : 1;
                return a.name.compareToIgnoreCase(b.name);
            }
        });
        return all;
    }

    private void refreshPlugins() {
        List<Plugin> all = allPlugins();
        pluginList.removeAllViews();
        int active = 0;
        int totalPatches = 0;
        for (final Plugin p : all) {
            if (p.enabled) { active++; totalPatches += p.patches.length(); }

            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.VERTICAL);
            row.setBackground(roundRect(COL_CARD2, 12));
            int pad = dp(10);
            row.setPadding(pad, pad, pad, pad);
            LinearLayout.LayoutParams rlp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            rlp.topMargin = dp(6);
            row.setLayoutParams(rlp);

            LinearLayout top = new LinearLayout(this);
            top.setOrientation(LinearLayout.HORIZONTAL);
            top.setGravity(Gravity.CENTER_VERTICAL);

            CheckBox cb = new CheckBox(this);
            cb.setChecked(p.enabled);
            cb.setTextColor(COL_TEXT);
            cb.setText((p.name == null ? p.id : p.name) + "  v" + p.version + (p.builtin ? "  [встроенный]" : ""));
            cb.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
            cb.setTypeface(Typeface.DEFAULT_BOLD);
            LinearLayout.LayoutParams cblp = new LinearLayout.LayoutParams(0,
                    ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            cb.setLayoutParams(cblp);
            cb.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
                @Override public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
                    if (p.builtin && "hard_mode".equals(p.id)) {
                        hardModeBox.setChecked(isChecked);
                        // hardModeBox listener updates prefs and refreshes
                    } else {
                        prefs.edit().putBoolean(KEY_PREFIX + p.id, isChecked).apply();
                        refreshPlugins();
                    }
                }
            });
            top.addView(cb);
            if (!p.builtin && p.fileName != null) {
                Button del = new Button(this);
                del.setText("✕");
                del.setTextColor(COL_ACCENT);
                del.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
                del.setBackgroundColor(Color.TRANSPARENT);
                del.setPadding(dp(10), 0, dp(6), 0);
                del.setOnClickListener(new View.OnClickListener() {
                    @Override public void onClick(View v) {
                        final File f = new File(pluginDir(), p.fileName);
                        new AlertDialog.Builder(HubActivity.this)
                                .setTitle("Удалить плагин?")
                                .setMessage(p.name)
                                .setPositiveButton("Удалить", new android.content.DialogInterface.OnClickListener() {
                                    @Override public void onClick(android.content.DialogInterface d, int w) {
                                        f.delete();
                                        prefs.edit().remove(KEY_PREFIX + p.id).apply();
                                        refreshPlugins();
                                    }
                                })
                                .setNegativeButton("Отмена", null)
                                .show();
                    }
                });
                top.addView(del);
            }
            row.addView(top);

            if (!TextUtils.isEmpty(p.description)) {
                TextView d = text(p.description, 12, COL_MUTED, false);
                d.setPadding(dp(30), dp(2), 0, 0);
                row.addView(d);
            }
            TextView meta = text(p.id + " • " + p.patches.length() + " патч(ей) • автор: " + p.author,
                    11, COL_MUTED, false);
            meta.setPadding(dp(30), dp(2), 0, 0);
            row.addView(meta);

            pluginList.addView(row);
        }
        if (all.isEmpty()) {
            pluginList.addView(text("Плагины не найдены", 13, COL_MUTED, false));
        }

        int mb = 0;
        File activeFile = new File(obbDir(), "active.obb.png");
        if (activeFile.exists()) mb = (int) (activeFile.length() / (1024 * 1024));
        String status = "Активных плагинов: " + active + " • патчей: " + totalPatches;
        if (mb > 0) status += " • OBB готов (" + mb + " МБ)";
        if (hardModeBox != null && hardModeBox.isChecked() && active == 0) {
            status = "Активных плагинов: 1 • хард-мод";
        }
        statusView.setText(status);
    }

    // ------------------------------------------------------------------
    // Plugin import
    // ------------------------------------------------------------------
    private void pickPlugin() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        try {
            startActivityForResult(i, REQ_IMPORT);
        } catch (Exception e) {
            toast("Не найдено приложение для выбора файла");
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQ_IMPORT || resultCode != RESULT_OK || data == null || data.getData() == null) return;
        final Uri uri = data.getData();
        new Thread(new Runnable() {
            @Override public void run() {
                try {
                    InputStream in = getContentResolver().openInputStream(uri);
                    if (in == null) throw new IOException("open failed");
                    ByteArrayOutputStream bos = new ByteArrayOutputStream();
                    byte[] buf = new byte[8192];
                    int r;
                    int total = 0;
                    while ((r = in.read(buf)) > 0) {
                        total += r;
                        if (total > 8 * 1024 * 1024) throw new IOException("file too large");
                        bos.write(buf, 0, r);
                    }
                    in.close();
                    String text = new String(bos.toByteArray(), StandardCharsets.UTF_8);
                    JSONObject o = new JSONObject(text);
                    if (!"openpudge-plugin".equals(o.optString("format"))) throw new Exception("Это не плагин OpenPudge (нет format=openpudge-plugin)");
                    if (o.optInt("format_version", 0) != 1) throw new Exception("Неподдерживаемая версия формата");
                    String id = sanitizeId(o.optString("id", ""));
                    if (id.isEmpty()) throw new Exception("В плагине нет корректного id");
                    final String fileName = id + ".opdp";
                    File out = new File(pluginDir(), fileName);
                    FileOutputStream fos = new FileOutputStream(out);
                    fos.write(bos.toByteArray());
                    fos.close();
                    prefs.edit().putBoolean(KEY_PREFIX + id, true).apply();
                    final String name = o.optString("name", id);
                    ui.post(new Runnable() {
                        @Override public void run() {
                            refreshPlugins();
                            toast("Плагин «" + name + "» установлен");
                        }
                    });
                } catch (final Exception e) {
                    ui.post(new Runnable() {
                        @Override public void run() {
                            toast("Ошибка импорта: " + e.getMessage());
                        }
                    });
                }
            }
        }).start();
    }

    // ------------------------------------------------------------------
    // Guide download
    // ------------------------------------------------------------------
    private void saveGuide() {
        try {
            InputStream in = getAssets().open("openpudge/OpenPudge_Plugin_Guide.md");
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int r;
            while ((r = in.read(buf)) > 0) bos.write(buf, 0, r);
            in.close();
            byte[] bytes = bos.toByteArray();
            String where;
            if (Build.VERSION.SDK_INT >= 29) {
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.MediaColumns.DISPLAY_NAME, "OpenPudge_Plugin_Guide.md");
                cv.put(MediaStore.MediaColumns.MIME_TYPE, "text/markdown");
                cv.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/OpenPudge");
                Uri item = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
                if (item == null) throw new IOException("MediaStore insert failed");
                OutputStream os = getContentResolver().openOutputStream(item);
                if (os == null) throw new IOException("openOutputStream failed");
                os.write(bytes);
                os.close();
                where = "Download/OpenPudge/OpenPudge_Plugin_Guide.md";
            } else {
                File dir = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "OpenPudge");
                if (!dir.exists()) dir.mkdirs();
                File f = new File(dir, "OpenPudge_Plugin_Guide.md");
                try {
                    FileOutputStream fos = new FileOutputStream(f);
                    fos.write(bytes);
                    fos.close();
                    where = f.getAbsolutePath();
                } catch (Exception e) {
                    File ext = getExternalFilesDir("OpenPudge");
                    if (ext == null) ext = obbDir();
                    if (!ext.exists()) ext.mkdirs();
                    File f2 = new File(ext, "OpenPudge_Plugin_Guide.md");
                    FileOutputStream fos = new FileOutputStream(f2);
                    fos.write(bytes);
                    fos.close();
                    where = f2.getAbsolutePath();
                }
            }
            new AlertDialog.Builder(this)
                    .setTitle("Гайд сохранён")
                    .setMessage("Файл: " + where + "\n\nПередай этот файл ИИ (например, ChatGPT/Claude/DeepSeek) " +
                            "и опиши идею плагина. Полученный .opdp импортируй сюда.")
                    .setPositiveButton("ОК", null)
                    .show();
        } catch (Exception e) {
            toast("Не удалось сохранить гайд: " + e.getMessage());
        }
    }

    // ------------------------------------------------------------------
    // OBB preparation + game launch
    // ------------------------------------------------------------------
    private void resetObbCache() {
        new AlertDialog.Builder(this)
                .setTitle("Сбросить кэш OBB?")
                .setMessage("Будут удалены base.obb.png и active.obb.png. При следующем запуске они будут созданы заново.")
                .setPositiveButton("Сбросить", new android.content.DialogInterface.OnClickListener() {
                    @Override public void onClick(android.content.DialogInterface d, int w) {
                        new File(obbDir(), "base.obb.png").delete();
                        new File(obbDir(), "active.obb.png").delete();
                        refreshPlugins();
                        toast("Кэш OBB сброшен");
                    }
                })
                .setNegativeButton("Отмена", null)
                .show();
    }

    private void setBusy(boolean busy) {
        playButton.setEnabled(!busy);
        playButton.setAlpha(busy ? 0.6f : 1f);
        if (busy) playButton.setText("⏳  Подготовка данных...");
        else playButton.setText("▶  ИГРАТЬ");
    }

    private void startGame() {
        setBusy(true);
        final List<Plugin> plugins = allPlugins();
        new Thread(new Runnable() {
            @Override public void run() {
                try {
                    prepareObb(plugins);
                    ui.post(new Runnable() {
                        @Override public void run() {
                            setBusy(false);
                            refreshPlugins();
                            android.content.Intent i = new android.content.Intent();
                            i.setClassName(HubActivity.this.getPackageName(), GAME_ACTIVITY);
                            i.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK);
                            try {
                                startActivity(i);
                            } catch (Exception e) {
                                toast("Не удалось запустить игру: " + e.getMessage());
                            }
                        }
                    });
                } catch (final Exception e) {
                    ui.post(new Runnable() {
                        @Override public void run() {
                            setBusy(false);
                            new AlertDialog.Builder(HubActivity.this)
                                    .setTitle("Ошибка подготовки игры")
                                    .setMessage(String.valueOf(e.getMessage()))
                                    .setPositiveButton("ОК", null)
                                    .show();
                        }
                    });
                }
            }
        }).start();
    }

    private String prepareObb(List<Plugin> plugins) throws IOException {
        File dir = obbDir();
        File base = new File(dir, "base.obb.png");
        File active = new File(dir, "active.obb.png");

        // 1. Ensure cached vanilla OBB matches the APK asset
        long assetSize;
        InputStream is = getAssets().open("main.obb.png", android.content.res.AssetManager.ACCESS_STREAMING);
        // get size via AssetFileDescriptor
        is.close();
        android.content.res.AssetFileDescriptor afd = getAssets().openFd("main.obb.png");
        assetSize = afd.getLength();
        afd.close();

        if (!base.exists() || base.length() != assetSize) {
            File tmp = new File(dir, "base.tmp");
            InputStream in = getAssets().open("main.obb.png", android.content.res.AssetManager.ACCESS_STREAMING);
            FileOutputStream out = new FileOutputStream(tmp);
            byte[] buf = new byte[1024 * 1024];
            int r;
            while ((r = in.read(buf)) > 0) out.write(buf, 0, r);
            out.getFD().sync();
            out.close();
            in.close();
            if (base.exists()) base.delete();
            if (!tmp.renameTo(base)) {
                // fallback stream copy
                copyFile(tmp, base);
                tmp.delete();
            }
        }

        // 2. Copy base -> active
        copyFile(base, active);

        // 3. Apply enabled plugin patches
        int applied = 0;
        RandomAccessFile raf = new RandomAccessFile(active, "rw");
        long len = raf.length();
        try {
            for (Plugin p : plugins) {
                if (!p.enabled) continue;
                for (int i = 0; i < p.patches.length(); i++) {
                    JSONObject patch = p.patches.optJSONObject(i);
                    if (patch == null) continue;
                    long off = patch.optLong("offset", -1);
                    String hex = patch.optString("hex", "");
                    byte[] bytes = hexToBytes(hex);
                    if (off < 0 || bytes.length == 0) throw new IOException("Плагин " + p.id + ": некорректный патч #" + (i + 1));
                    if (off + bytes.length > len) {
                        throw new IOException("Плагин " + p.id + " несовместим с этой версией OBB (смещение " + off + " за пределами файла)");
                    }
                    raf.seek(off);
                    raf.write(bytes);
                    applied++;
                }
            }
            raf.getFD().sync();
        } finally {
            raf.close();
        }
        return "applied " + applied;
    }

    private void copyFile(File src, File dst) throws IOException {
        FileInputStream in = new FileInputStream(src);
        FileOutputStream out = new FileOutputStream(dst);
        byte[] buf = new byte[1024 * 1024];
        int r;
        try {
            while ((r = in.read(buf)) > 0) out.write(buf, 0, r);
            out.getFD().sync();
        } finally {
            try { in.close(); } catch (Exception ignored) { }
            try { out.close(); } catch (Exception ignored) { }
        }
    }

    private byte[] hexToBytes(String hex) {
        if (hex == null) return new byte[0];
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < hex.length(); i++) {
            char c = hex.charAt(i);
            if ((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F')) sb.append(c);
        }
        if (sb.length() == 0 || (sb.length() % 2) != 0) return new byte[0];
        byte[] out = new byte[sb.length() / 2];
        for (int i = 0; i < out.length; i++) {
            out[i] = (byte) Integer.parseInt(sb.substring(i * 2, i * 2 + 2), 16);
        }
        return out;
    }
}
