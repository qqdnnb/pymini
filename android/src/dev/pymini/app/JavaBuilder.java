package dev.pymini.app;

import android.content.Context;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;

/** 在 App 内用 ECJ 编译 Java（工具链以 dex 形式随 APK 分发）。 */
public class JavaBuilder {
    private final Context context;

    public JavaBuilder(Context context) {
        this.context = context;
    }

    private File toolsDir() {
        File dir = new File(context.getFilesDir(), "tools");
        if (!dir.exists()) {
            dir.mkdirs();
        }
        return dir;
    }

    private File ensureAsset(String name) throws Exception {
        File target = new File(toolsDir(), name);
        if (target.exists() && target.length() > 0) {
            return target;
        }
        try (InputStream in = context.getAssets().open("tools/" + name);
             FileOutputStream out = new FileOutputStream(target)) {
            byte[] buffer = new byte[65536];
            int count;
            while ((count = in.read(buffer)) > 0) {
                out.write(buffer, 0, count);
            }
        }
        return target;
    }

    private ClassLoader compilerLoader() throws Exception {
        File ecj = ensureAsset("ecj.dex");
        return new dalvik.system.DexClassLoader(ecj.getAbsolutePath(),
                toolsDir().getAbsolutePath(), null, context.getClassLoader());
    }

    public String compile(String className, String source) {
        StringBuilder log = new StringBuilder();
        try {
            File androidJar = ensureAsset("android.jar");
            File work = new File(toolsDir(), "work");
            File srcDir = new File(work, "src");
            File outDir = new File(work, "classes");
            srcDir.mkdirs();
            outDir.mkdirs();
            File sourceFile = new File(srcDir, className.replace('.', '/') + ".java");
            sourceFile.getParentFile().mkdirs();
            try (FileOutputStream out = new FileOutputStream(sourceFile)) {
                out.write(source.getBytes(StandardCharsets.UTF_8));
            }
            ClassLoader loader = compilerLoader();
            Class<?> batch = Class.forName("org.eclipse.jdt.core.compiler.batch.BatchCompiler", true, loader);
            Method compile = batch.getMethod("compile", String.class, PrintWriter.class,
                    PrintWriter.class, Class.forName("org.eclipse.jdt.core.compiler.CompilationProgress", true, loader));
            StringWriter outWriter = new StringWriter();
            StringWriter errWriter = new StringWriter();
            String commandLine = "-proc:none -source 8 -target 8 -cp " + androidJar.getAbsolutePath()
                    + " -d " + outDir.getAbsolutePath() + " " + sourceFile.getAbsolutePath();
            Object ok = compile.invoke(null, commandLine,
                    new PrintWriter(outWriter), new PrintWriter(errWriter), null);
            log.append("command: ").append(commandLine).append("\n");
            if (outWriter.getBuffer().length() > 0) {
                log.append(outWriter).append("\n");
            }
            if (errWriter.getBuffer().length() > 0) {
                log.append(errWriter).append("\n");
            }
            log.append("compiled: ").append(Boolean.TRUE.equals(ok)).append("\n");
            File[] classes = outDir.listFiles();
            log.append("classes: ").append(classes == null ? 0 : classes.length);
        } catch (Throwable err) {
            StringWriter trace = new StringWriter();
            err.printStackTrace(new PrintWriter(trace));
            log.append("编译失败：").append(trace);
        }
        return log.toString();
    }
}
