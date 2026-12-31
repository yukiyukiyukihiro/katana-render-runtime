#[cfg(feature = "embedded-v8")]
mod runtime_path;

pub use katana_render_contract::{
    DiagramKind, RenderConfig, RenderContext, RenderDiagnostics, RenderError, RenderInput,
    RenderKind, RenderOutput, RenderPolicy, RenderThemeMode, RenderThemeSnapshot, Renderer,
    RendererProfile, RuntimeVersion,
};
#[cfg(feature = "embedded-v8")]
pub use katana_render_drawio::DrawioRenderer;
#[cfg(feature = "embedded-v8")]
pub use katana_render_html::{
    HTML_BROWSER_MAX_SOURCE_BYTES, HtmlArtifactError, HtmlArtifactProvenance, HtmlArtifactStore,
    HtmlBrowserError, HtmlBrowserFrame, HtmlBrowserInput, HtmlBrowserNavigation,
    HtmlBrowserNavigationEvent, HtmlBrowserOrigin, HtmlBrowserOverflowPolicy,
    HtmlBrowserPixelFormat, HtmlBrowserScrollMetrics, HtmlBrowserSession, HtmlBrowserSessionState,
    HtmlBrowserSource, HtmlBrowserViewport, HtmlFrameArtifact, HtmlRenderInput, HtmlRenderOutput,
    HtmlRenderer, HtmlRuntime, HtmlRuntimeError, HtmlRuntimeSession,
};
#[cfg(feature = "embedded-v8")]
pub use katana_render_mathjax::MathJaxRenderer;
#[cfg(feature = "embedded-v8")]
pub use katana_render_mermaid::MermaidRenderer;
#[cfg(feature = "embedded-v8")]
pub use katana_render_plantuml::PlantUmlRenderer;
#[cfg(feature = "embedded-v8")]
pub use runtime_path::RuntimePathResolver;

#[cfg(feature = "node-mermaid")]
pub use katana_render_mermaid::NodeMermaidRenderer;
