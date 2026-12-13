# App 内打包 APK（AIDE-lite）

## 能做什么

在手机上把项目里的 Java 源码编译成 dex，塞进预编译模板，重新签名，输出可安装 APK。

## 用法

1. 项目页 →「＋ 新建 Java 项目（可打包 APK）」，会自带 `user/App.java`；
2. 入口必须是：

   ```java
   package user;
   import android.app.Activity;
   public class App {
       public static void main(Activity activity) { /* 你的界面 */ }
   }
   ```

3. 更多 →「打包 APK」，填应用名、版本名，可选 PNG 图标；
4. 生成后点「安装」，或到 `Download/<名字>.apk` 手动安装。

## 实现

| 步骤 | 工具 |
|---|---|
| Java → class | 内置 ECJ（`ecj.dex`，DexClassLoader 加载） |
| class → dex | 内置 d8（`d8.dex`） |
| 资源/模板 | 预编译 `template.apk`（固定包名 `dev.pymini.userapp`） |
| 应用名 | `resources.arsc` 里 32 字节占位等长替换 |
| 版本名 | `AndroidManifest.xml` 里 UTF-16LE 占位等长替换 |
| 图标 | 替换 `res/mipmap/ic_launcher.png` |
| 签名 | 内置 apksig + 固定 keystore |

## 已知限制

- 包名固定为 `dev.pymini.userapp`（改包名需要 aapt2 编译资源，手机端没有）；
- `versionCode` 固定为 1（只改了显示用的 `versionName`）；
- `targetSdk 28`，仅用于侧载；
- 只能一个入口 `user.App.main(Activity)`，不支持多 Activity/自定义 manifest 权限；
- 编译在手机上比电脑慢，首次打包需要解压 `android.jar`（约 15MB）；
- 工具链让 APK 体积增加约 38MB。

## 验证记录（2026-12）

在开发环境（Linux + JDK21 + Android SDK）上用**与 App 相同的代码路径**验证：

- ECJ 编译继承 `android.app.Activity` 的类 → 成功；
- d8 反射调用（`D8Command.builder` / `addProgramFiles` / `setOutput` / `D8.run`）→ 生成 dex；
- apksig 反射调用（`ApkSigner$SignerConfig$Builder` / `ApkSigner$Builder`）→ 签名通过；
- 直接调用 `JavaBuilder.patchLabel` / `patchVersion` 处理模板后重新签名，`aapt2 dump badging` 显示：
  - `application-label:'我的应用'`
  - `versionName:'3.2.1'`

App 内唯一未在本机验证的是 Android 上的 `DexClassLoader` 加载（本环境无模拟器），需要真机实测。
