# Native Mobile (SwiftUI & Jetpack Compose) Craft Reference

### SwiftUI & iOS Platform Idioms
- **Navigation, sheets & alerts:**
  - Build hierarchy on `NavigationStack` with collapsing large titles (`headerLargeTitleEnabled` / `.navigationTitle`), standard bottom `TabView` (tab switches never slide), and `.sheet` with `.presentationDetents`, visible grabber, swipe-to-dismiss, and interactive undimmed detents (never centered web dialogs or X-only sheets) (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-router/references/form-sheet.md`; SwiftUI modifier names: `SOURCE: original` / Apple HIG).
  - Reserve native alerts for uncommon irreversible actions; keep form validation inline and offer undo for routine reversible actions (`expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md`; `emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`).
- **Materials, Liquid Glass & low-shadow hierarchy:**
  - iOS is a low-shadow platform: organize screens with inset-grouped `List` surfaces, semantic UIKit/SwiftUI colors (`systemBackground`, `secondarySystemBackground`, `label`, `separator`), and floating translucent chrome (`Material` / iOS 26+ Liquid Glass) with content scrolling beneath and scroll-edge fades instead of hard 1px dividers or heavy drop shadows (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-native-ui/references/visual-effects.md`).
  - Do not clip Liquid Glass containers with external masks or animate their opacity — let glass clip via its own shape and animate content around a stable glass surface (`expo/skills@a857fb5:plugins/expo/skills/expo-native-ui/references/visual-effects.md`).
  - Degrade cleanly for `accessibilityReduceTransparency` (opaque solid backgrounds, no blur/glass), `accessibilityReduceMotion` (cross-fades over slides/springs/overshoot), and `colorSchemeContrast` (near-solid fills with contrasting borders) (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`).
- **SF Symbols & Dynamic Type:**
  - Use SF Symbols matched to adjacent text weight, `.fill` variants for selected states, and restrained symbol animations (`bounce`/`pulse`) (`expo/skills@a857fb5:plugins/expo/skills/expo-native-ui/references/icons.md`).
  - Follow Apple's type ramp (`largeTitle` 34pt → `title` 22pt → `headline`/`body` 17pt → `subhead` 15pt → `caption` 12pt) with system optical sizing and size-specific tracking; build rows with padding and `minHeight` so Dynamic Type scales cleanly to accessibility sizes without clipping or disabling scaling (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/SKILL.md`).
- **Modern SwiftUI state & concurrency architecture (Swift 6.2+):**
  - Model domain data as `struct` and mutually exclusive UI state as `enum` (making invalid combinations unrepresentable); use `@Observable` instead of `ObservableObject` + `@Published` (`emilkowalski/skills@cdc447a:skills/write-swift/SKILL.md`).
  - `View` and `@State` are `@MainActor`-isolated; enable Approachable Concurrency + `MainActor` default isolation on app modules (keep general libraries `nonisolated`), offloading CPU work via `@concurrent` only after Instruments proves a hang (`emilkowalski/skills@cdc447a:skills/write-swift/SKILL.md`).
  - Keep `withAnimation` synchronous inside gesture/button callbacks on the exact input frame before spawning `Task { }` for async work; inside off-main-thread `@Sendable` closures (`visualEffect`, `Shape.path(in:)`, `Layout`, `onGeometryChange`), copy value properties in capture lists instead of capturing `self` (`emilkowalski/skills@cdc447a:skills/write-swift/SKILL.md`):
    ```swift
    .visualEffect { [pulse] effect, proxy in
      effect.blur(radius: pulse ? 2 : 0)
    }
    ```

### Jetpack Compose & Android Material 3 Idioms
- **Material 3 tonal elevation & dynamic color:**
  - Drive surfaces from Material 3 semantic color roles (`surface`, `surfaceVariant`, `onSurface`, `onSurfaceVariant`, `primary`, `outlineVariant`) backed by Android 12+ wallpaper-derived dynamic color (`dynamicLightColorScheme` / `dynamicDarkColorScheme` in Compose; `Color.android.dynamic.*` in Expo) (`expo/skills@a857fb5:plugins/expo/skills/expo-native-ui/SKILL.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-ui/references/jetpack-compose.md`; Compose M3 `dynamic*ColorScheme` API: `SOURCE: original` / Material Design 3).
  - Express hierarchy through Material 3 tonal surface stepping and restrained elevation levels rather than iOS-style backdrop blur or heavy black drop shadows (`expo/skills@a857fb5:.claude/skills/expo-skill-eval/references/design-rubric.md`; Material 3 tonal elevation spec: `SOURCE: original` / Material Design 3).
- **Material 3 navigation, chrome & controls:**
  - Cap bottom `NavigationBar` at **≤5** top-level destinations (Material constraint), use standard left-aligned `TopAppBar` (not iOS centered/large-title chrome), reserve a `FloatingActionButton` for the screen's single primary creation action where appropriate, and use Material ripple feedback (`expo/skills@a857fb5:plugins/expo/skills/expo-router/references/tabs.md`; `expo/skills@a857fb5:.claude/skills/expo-skill-eval/references/design-rubric.md`).
  - Use Material Symbols XML vector drawables (`assets/icons/*.xml`) and cap `ModalBottomSheet` at ≤3 detents with explicit dismissal/drag cues since Android does not rely on iOS grabbers alone (`expo/skills@a857fb5:plugins/expo/skills/expo-ui/references/jetpack-compose.md`; `emilkowalski/skills@cdc447a:skills/animate-expo/RECIPES.md`).
- **Edge-to-edge layouts & IME insets:**
  - Call `enableEdgeToEdge()` in `ComponentActivity` so surfaces draw behind transparent status and gesture-navigation bars, then pad interactive chrome and scrollable lists via `Scaffold` `innerPadding` and `WindowInsets` (`safeDrawing`, `navigationBars`, `ime`) paired with `adjustResize` (`softwareKeyboardLayoutMode: "resize"`) so focused inputs and primary buttons never sit beneath the keyboard (`expo/skills@a857fb5:plugins/expo/skills/expo-router/references/tabs.md`; `enableEdgeToEdge()` & `WindowInsets`: `SOURCE: original` / Android Developers — absent from the three surveyed repos).
- **Predictive back navigation:**
  - Support Android 14+ predictive back animations by routing navigation and sheet dismissal through standard `NavController`, `ModalBottomSheet`, and `PredictiveBackHandler` rather than blocking system back events with custom non-interruptible overlays (`SOURCE: original` / Android Developers — absent from the three surveyed repos).

### Avoiding the Cross-Platform Uncanny Valley
- **Eliminate "Cross-Platform Costume":**

| Platform | Must Use (Native Idiom) | Never Borrow From Other OS | Citation |
|---|---|---|---|
| **iOS** | Large titles, inset-grouped `List`, SF Symbols, Liquid Glass/materials, swipe-back | FAB, Material ripple, Android XML icons | `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md` |
| **Android** | Material 3 tonal surfaces, `TopAppBar`, FAB where appropriate, Material Symbols, ripple | iOS back-chevrons, large collapsing titles, iOS switches, SF Symbols | `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md` |

- **One icon & type system per OS:** Ship SF Symbols + SF Pro on iOS and Material Symbols + Roboto on Android — never mix icon families or substitute emoji; adopt a custom brand font only when explicitly requested and verified across weights and system font scaling (`expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-native-ui/references/icons.md`).
- **Commit cleanly to OS-native OR documented brand-neutral:** Either follow each platform's HIG/Material 3 conventions or adopt a deliberate, documented platform-neutral interaction language (e.g., uniform `scale(0.97)` press on both platforms rather than ripple on Android only) — accidental hybrids cause uncanny valley (`emilkowalski/skills@cdc447a:skills/animate-expo/SKILL.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md`).
- **Grade platforms independently:** Genuine OS differences (status bar, font metrics, control chrome, safe areas) are expected; shipping an iOS-only idiom verbatim on Android is a visual defect (`expo/skills@a857fb5:.claude/skills/expo-skill-eval/references/design-rubric.md`).

