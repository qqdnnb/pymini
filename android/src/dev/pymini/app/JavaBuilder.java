package dev.pymini.app;

import android.content.Context;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.lang.reflect.Method;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

/** AIDE-lite：ECJ 编译 Java → d8 生成 dex → 替换模板 → apksig 重签。 */
public class JavaBuilder {
    private final Context context;

    public JavaBuilder(Context context) {
        this.context = context;
    }

    private File toolsDir() {
        File dir = new File(context.getFilesDir(), "tools");
        dir.mkdirs();
        return dir;
    }

    private File asset(String name) throws Exception {
        File target = new File(toolsDir(), name);
        if (target.exists() && target.length() > 0) return target;
        target.getParentFile().mkdirs();
        try (InputStream in = context.getAssets().open("tools/" + name);
             FileOutputStream out = new FileOutputStream(target)) {
            byte[] buffer = new byte[65536];
            int n;
            while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
        }
        return target;
    }

    private dalvik.system.DexClassLoader loader(String dexName) throws Exception {
        File dex = asset(dexName);
        return new dalvik.system.DexClassLoader(dex.getAbsolutePath(),
                toolsDir().getAbsolutePath(), null, context.getClassLoader());
    }

    private static String read(File file) throws Exception {
        return new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8);
    }

    private static void write(File file, String text) throws Exception {
        file.getParentFile().mkdirs();
        Files.write(file.toPath(), text.getBytes(StandardCharsets.UTF_8));
    }

    public String compileSources(List<String> classNames, List<String> sources) {
        StringBuilder log = new StringBuilder();
        try {
            File androidJar = asset("android.jar");
            File work = new File(toolsDir(), "work");
            File srcDir = new File(work, "src");
            File outDir = new File(work, "classes");
            deleteTree(outDir);
            outDir.mkdirs();
            for (int i = 0; i < sources.size(); i++) {
                write(new File(srcDir, classNames.get(i).replace('.', '/') + ".java"), sources.get(i));
            }
            dalvik.system.DexClassLoader ecj = loader("ecj.dex");
            Class<?> batch = Class.forName("org.eclipse.jdt.core.compiler.batch.BatchCompiler", true, ecj);
            Class<?> progress = Class.forName("org.eclipse.jdt.core.compiler.CompilationProgress", true, ecj);
            Method compile = batch.getMethod("compile", String.class, PrintWriter.class, PrintWriter.class, progress);
            StringWriter out = new StringWriter();
            StringWriter err = new StringWriter();
            StringBuilder cmd = new StringBuilder("-proc:none -source 8 -target 8 -cp ")
                    .append(androidJar.getAbsolutePath()).append(" -d ").append(outDir.getAbsolutePath());
            for (int i = 0; i < sources.size(); i++) {
                cmd.append(" ").append(new File(srcDir, classNames.get(i).replace('.', '/') + ".java").getAbsolutePath());
            }
            Object ok = compile.invoke(null, cmd.toString(), new PrintWriter(out), new PrintWriter(err), null);
            log.append("ECJ: ").append(Boolean.TRUE.equals(ok) ? "成功" : "失败").append("\n");
            if (out.getBuffer().length() > 0) log.append(out).append("\n");
            if (err.getBuffer().length() > 0) log.append(err).append("\n");
            return log.toString();
        } catch (Throwable err) {
            StringWriter trace = new StringWriter();
            err.printStackTrace(new PrintWriter(trace));
            return "编译异常：\n" + trace;
        }
    }

    /** 编译模板 MainActivity + 用户 user.App，生成可安装 APK。 */
    public String buildTestApk(String appName, String sourceCode) {
        try {
            org.json.JSONObject files = new org.json.JSONObject();
            files.put("user/App.java", sourceCode);
            return buildApk(appName, "1.0", files.toString(), null);
        } catch (Exception err) {
            return "打包失败：" + err;
        }
    }

    private void runD8(File classesDir, File outDir, File androidJar) throws Exception {
        dalvik.system.DexClassLoader d8 = loader("d8.dex");
        Class<?> commandClass = Class.forName("com.android.tools.r8.D8Command", true, d8);
        Class<?> d8Class = Class.forName("com.android.tools.r8.D8", true, d8);
        Class<?> modeClass = Class.forName("com.android.tools.r8.OutputMode", true, d8);
        Object builder = commandClass.getMethod("builder").invoke(null);
        Class<?> builderClass = builder.getClass();
        Path[] programs = collectClasses(classesDir);
        builderClass.getMethod("addProgramFiles", Path[].class).invoke(builder, (Object) programs);
        builderClass.getMethod("addLibraryFiles", Path[].class)
                .invoke(builder, (Object) new Path[]{androidJar.toPath()});
        builderClass.getMethod("setMinApiLevel", int.class).invoke(builder, 23);
        Object mode = Enum.valueOf((Class) modeClass, "DexIndexed");
        builderClass.getMethod("setOutput", Path.class, modeClass).invoke(builder, outDir.toPath(), mode);
        Object command = builderClass.getMethod("build").invoke(builder);
        d8Class.getMethod("run", commandClass).invoke(null, command);
    }

    private Path[] collectClasses(File dir) throws Exception {
        List<Path> list = new ArrayList<>();
        Files.walk(dir.toPath()).filter(p -> p.toString().endsWith(".class")).forEach(list::add);
        return list.toArray(new Path[0]);
    }

    private void repackTemplate(File classesDex, File output, String appName, String versionName, byte[] icon) throws Exception {
        File template = asset("template.apk");
        try (ZipFile zip = new ZipFile(template);
             ZipOutputStream out = new ZipOutputStream(new FileOutputStream(output))) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                String name = entry.getName();
                if (name.startsWith("META-INF/") || name.equals("classes.dex")) continue;
                out.putNextEntry(new ZipEntry(name));
                if (name.equals("resources.arsc")) {
                    byte[] data = readAll(zip.getInputStream(entry));
                    out.write(patchLabel(data, appName));
                } else if (name.equals("AndroidManifest.xml")) {
                    byte[] data = readAll(zip.getInputStream(entry));
                    out.write(patchVersion(data, versionName));
                } else if (icon != null && name.startsWith("res/") && name.endsWith("ic_launcher.png")) {
                    out.write(icon);
                } else {
                    try (InputStream in = zip.getInputStream(entry)) {
                        byte[] buffer = new byte[65536];
                        int n;
                        while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
                    }
                }
                out.closeEntry();
            }
            out.putNextEntry(new ZipEntry("classes.dex"));
            Files.copy(classesDex.toPath(), out);
            out.closeEntry();
        }
    }

    private static byte[] readAll(InputStream in) throws Exception {
        java.io.ByteArrayOutputStream buffer = new java.io.ByteArrayOutputStream();
        byte[] chunk = new byte[65536];
        int n;
        while ((n = in.read(chunk)) > 0) buffer.write(chunk, 0, n);
        return buffer.toByteArray();
    }

    /** 把 resources.arsc 里的 32 字节占位标签替换为应用名（等长，UTF-8，空格填充）。 */
    private static byte[] patchLabel(byte[] data, String appName) {
        byte[] placeholder = "PPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPP".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        int index = -1;
        outer:
        for (int i = 0; i + placeholder.length <= data.length; i++) {
            for (int j = 0; j < placeholder.length; j++) {
                if (data[i + j] != placeholder[j]) continue outer;
            }
            index = i;
            break;
        }
        if (index < 0) return data;
        String name = (appName == null || appName.trim().isEmpty()) ? "pymini App" : appName.trim();
        byte[] raw = name.getBytes(java.nio.charset.StandardCharsets.UTF_8);
        if (raw.length > placeholder.length) {
            // 按字符边界截断
            int cut = 0;
            for (int i = 0; i < name.length(); i++) {
                int size = String.valueOf(name.charAt(i)).getBytes(java.nio.charset.StandardCharsets.UTF_8).length;
                if (cut + size > placeholder.length) break;
                cut += size;
            }
            raw = name.substring(0, Math.max(cut, 0)).getBytes(java.nio.charset.StandardCharsets.UTF_8);
        }
        byte[] result = data.clone();
        System.arraycopy(raw, 0, result, index, raw.length);
        for (int i = raw.length; i < placeholder.length; i++) {
            result[index + i] = ' ';
        }
        return result;
    }

    private static byte[] patchVersion(byte[] data, String versionName) {
        String placeholder = "VVVVVVVVVVVV";
        byte[] needle = placeholder.getBytes(java.nio.charset.StandardCharsets.UTF_16LE);
        int index = -1;
        outer:
        for (int i = 0; i + needle.length <= data.length; i++) {
            for (int j = 0; j < needle.length; j++) {
                if (data[i + j] != needle[j]) continue outer;
            }
            index = i;
            break;
        }
        if (index < 0) return data;
        String version = (versionName == null || versionName.trim().isEmpty()) ? "1.0" : versionName.trim();
        if (version.length() > placeholder.length()) version = version.substring(0, placeholder.length());
        StringBuilder padded = new StringBuilder(version);
        while (padded.length() < placeholder.length()) padded.append(' ');
        byte[] raw = padded.toString().getBytes(java.nio.charset.StandardCharsets.UTF_16LE);
        byte[] result = data.clone();
        System.arraycopy(raw, 0, result, index, raw.length);
        return result;
    }

    private void signApk(File input, File output) throws Exception {
        KeyStore store = KeyStore.getInstance("JKS");
        try (InputStream in = new java.io.FileInputStream(asset("keystore.bin"))) {
            store.load(in, "android".toCharArray());
        }
        PrivateKey key = (PrivateKey) store.getKey("pymini", "android".toCharArray());
        X509Certificate cert = (X509Certificate) store.getCertificate("pymini");
        dalvik.system.DexClassLoader apksig = loader("apksig.dex");
        Class<?> signer = Class.forName("com.android.apksig.ApkSigner", true, apksig);
        Class<?> configClass = Class.forName("com.android.apksig.ApkSigner$SignerConfig", true, apksig);
        Class<?> configBuilder = Class.forName("com.android.apksig.ApkSigner$SignerConfig$Builder", true, apksig);
        Object cb = configBuilder.getConstructor(String.class, PrivateKey.class, List.class)
                .newInstance("pymini", key, Collections.singletonList(cert));
        Object config = configBuilder.getMethod("build").invoke(cb);
        Class<?> builderClass = Class.forName("com.android.apksig.ApkSigner$Builder", true, apksig);
        Object builder = builderClass.getConstructor(List.class).newInstance(Collections.singletonList(config));
        builderClass.getMethod("setInputApk", File.class).invoke(builder, input);
        builderClass.getMethod("setOutputApk", File.class).invoke(builder, output);
        builderClass.getMethod("setV1SigningEnabled", boolean.class).invoke(builder, true);
        builderClass.getMethod("setV2SigningEnabled", boolean.class).invoke(builder, true);
        Object signerInstance = builderClass.getMethod("build").invoke(builder);
        signerInstance.getClass().getMethod("sign").invoke(signerInstance);
    }

    private static void deleteTree(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) for (File child : children) deleteTree(child);
        file.delete();
    }

    private static String lastApkPath = null;

    public static String lastApk() {
        return lastApkPath;
    }

    /** filesJson: {"user/App.java": "源码", ...} */
    public String buildApk(String appName, String versionName, String filesJson, String iconBase64) {
        StringBuilder log = new StringBuilder();
        try {
            org.json.JSONObject files = new org.json.JSONObject(filesJson);
            List<String> names = new ArrayList<>();
            List<String> sources = new ArrayList<>();
            names.add("dev.pymini.userapp.MainActivity");
            sources.add(read(asset("template-src/MainActivity.java")));
            java.util.Iterator<String> keys = files.keys();
            while (keys.hasNext()) {
                String path = keys.next();
                String className = path.replaceAll("\\.java$", "").replace('/', '.').replace('\\', '.');
                names.add(className);
                sources.add(files.getString(path));
            }
            if (names.size() < 2) {
                return "项目里没有 .java 文件（例如 user/App.java）";
            }
            String result = compileSources(names, sources);
            log.append(result);
            if (!result.contains("ECJ: 成功")) return log.toString();

            File dexDir = new File(toolsDir(), "work/dex");
            deleteTree(dexDir);
            dexDir.mkdirs();
            runD8(new File(toolsDir(), "work/classes"), dexDir, asset("android.jar"));
            File userDex = new File(dexDir, "classes.dex");
            if (!userDex.exists()) return log.append("d8 未生成 classes.dex\n").toString();

            File unsigned = new File(toolsDir(), "work/app-unsigned.apk");
            byte[] icon = null;
            if (iconBase64 != null && !iconBase64.isEmpty()) {
                icon = android.util.Base64.decode(iconBase64, android.util.Base64.DEFAULT);
            }
            repackTemplate(userDex, unsigned, appName, versionName, icon);
            File signed = new File(toolsDir(), "work/app-signed.apk");
            signApk(unsigned, signed);
            log.append("APK 生成：" ).append(signed.length()).append(" bytes\n");

            File exported = exportToDownload(appName, signed);
            lastApkPath = exported.getAbsolutePath();
            log.append("已保存：").append(lastApkPath).append("\n");
            log.append("包名 dev.pymini.userapp，可直接安装。\n");
        } catch (Throwable err) {
            StringWriter trace = new StringWriter();
            err.printStackTrace(new PrintWriter(trace));
            log.append("打包失败：\n").append(trace);
        }
        return log.toString();
    }

    private File exportToDownload(String appName, File apk) throws Exception {
        String safe = (appName == null || appName.trim().isEmpty() ? "pymini-app" : appName.trim())
                .replaceAll("[^\\w\\u4e00-\\u9fff.-]", "_");
        if (!safe.toLowerCase().endsWith(".apk")) safe = safe + ".apk";
        File downloads = android.os.Environment.getExternalStoragePublicDirectory(
                android.os.Environment.DIRECTORY_DOWNLOADS);
        File target = new File(downloads, safe);
        try {
            Files.copy(apk.toPath(), target.toPath(),
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            return target;
        } catch (Throwable err) {
            File fallback = new File(context.getExternalFilesDir(null), safe);
            Files.copy(apk.toPath(), fallback.toPath(),
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            return fallback;
        }
    }

    public String compile(String className, String source) {
        List<String> names = new ArrayList<>();
        names.add(className);
        List<String> sources = new ArrayList<>();
        sources.add(source);
        return compileSources(names, sources);
    }
}
