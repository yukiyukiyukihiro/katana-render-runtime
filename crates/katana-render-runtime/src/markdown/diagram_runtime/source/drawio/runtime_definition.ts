import { SharedDomFragments } from "#shared/dom_fragments";
import {
  RuntimeBundleDefinition,
  type RuntimeFragment,
  RuntimeFragmentFactory,
} from "#shared/runtime_bundle";

const DRAWIO_JS_RUNTIME = "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime";

export const DrawioRuntimeBundleDefinition = {
  create(): RuntimeBundleDefinition {
    return new RuntimeBundleDefinition(
      "drawio",
      "drawio-runtime.min.js",
      [...SharedDomFragments.all(), ...drawioRuntimeFragments()],
      DRAWIO_RUNTIME_ENTRYPOINT,
    );
  },
};
function drawioRuntimeFragments(): RuntimeFragment[] {
  return [
    drawioFragment("drawio-globals.js", "drawio_globals.js"),
    drawioFragment("drawio-node-classes.js", "drawio_node_classes.js"),
    drawioFragment("drawio-resources.js", "drawio_resources.js"),
    drawioFragment("drawio-stencils.js", "drawio_stencils.js"),
    drawioFragment("drawio-xml-document.js", "drawio_xml_document.js"),
    drawioFragment("drawio-mx-adapter.js", "drawio_mx_adapter.js"),
    RuntimeFragmentFactory.transformed(
      "drawio-runtime-adapter.js",
      `${DRAWIO_JS_RUNTIME}/drawio_runtime_adapter.js`,
      "drawio-runtime-adapter-without-installer",
    ),
    drawioFragment("drawio-svg-source-crop.js", "drawio_svg_source_crop.js"),
    drawioFragment(
      "drawio-svg-source-crop-measurement.js",
      "drawio_svg_source_crop_measurement.js",
    ),
    drawioFragment("drawio-svg-crop.js", "drawio_svg_crop.js"),
    drawioFragment("drawio-svg-crop-swimlane.js", "drawio_svg_crop_swimlane.js"),
    drawioFragment("drawio-svg-crop-content-box.js", "drawio_svg_crop_content_box.js"),
    drawioFragment("drawio-svg-crop-transforms.js", "drawio_svg_crop_transforms.js"),
    drawioFragment("drawio-svg-crop-export-padding.js", "drawio_svg_crop_export_padding.js"),
    drawioFragment("drawio-svg-source-styles.js", "drawio_svg_source_styles.js"),
    drawioFragment("drawio-svg-light-dark.js", "drawio_svg_light_dark.js"),
    drawioFragment("drawio-svg-paint.js", "drawio_svg_paint.js"),
    drawioFragment("drawio-svg-color-context.js", "drawio_svg_color_context.js"),
    drawioFragment(
      "drawio-svg-color-context-paint-rules.js",
      "drawio_svg_color_context_paint_rules.js",
    ),
    drawioFragment("drawio-svg-azure-colors.js", "drawio_svg_azure_colors.js"),
    drawioFragment(
      "drawio-svg-stencil-placeholder-colors.js",
      "drawio_svg_stencil_placeholder_colors.js",
    ),
    drawioFragment("drawio-svg-colors.js", "drawio_svg_colors.js"),
    drawioFragment("drawio-svg-colors-resolution.js", "drawio_svg_colors_resolution.js"),
    drawioFragment("drawio-svg-colors-tables.js", "drawio_svg_colors_tables.js"),
    drawioFragment("drawio-svg-gcp-colors.js", "drawio_svg_gcp_colors.js"),
    drawioFragment("drawio-svg-shape-colors.js", "drawio_svg_shape_colors.js"),
    drawioFragment(
      "drawio-svg-style-color-tables-data-01.js",
      "drawio_svg_style_color_tables_core.js",
    ),
    drawioFragment(
      "drawio-svg-style-color-tables-data-02.js",
      "drawio_svg_style_color_tables_theme.js",
    ),
    drawioFragment(
      "drawio-svg-style-color-tables-data-03.js",
      "drawio_svg_style_color_tables_gray.js",
    ),
    drawioFragment("drawio-svg-style-color-tables.js", "drawio_svg_style_color_tables.js"),
    drawioFragment("drawio-svg-style-color-parse.js", "drawio_svg_style_color_parse.js"),
    drawioFragment("drawio-svg-style-colors.js", "drawio_svg_style_colors.js"),
    drawioFragment("drawio-svg-shadow.js", "drawio_svg_shadow.js"),
    drawioFragment("drawio-svg-source-labels.js", "drawio_svg_source_labels.js"),
    drawioFragment("drawio-svg-labels.js", "drawio_svg_labels.js"),
    drawioFragment("drawio-svg-rich-text-labels.js", "drawio_svg_rich_text_labels.js"),
    drawioFragment("drawio-svg-label-clip.js", "drawio_svg_label_clip.js"),
    drawioFragment("drawio-svg-label-wrap.js", "drawio_svg_label_wrap.js"),
    drawioFragment("drawio-svg-html-text-styles.js", "drawio_svg_html_text_styles.js"),
    drawioFragment(
      "drawio-svg-html-text-styles-alignment.js",
      "drawio_svg_html_text_styles_alignment.js",
    ),
    drawioFragment(
      "drawio-svg-html-text-styles-constants.js",
      "drawio_svg_html_text_styles_constants.js",
    ),
    drawioFragment("drawio-svg-html-text-spacing.js", "drawio_svg_html_text_spacing.js"),
    drawioFragment("drawio-svg-html-text-labels.js", "drawio_svg_html_text_labels.js"),
    drawioFragment(
      "drawio-svg-html-text-labels-install.js",
      "drawio_svg_html_text_labels_install.js",
    ),
    drawioFragment(
      "drawio-svg-html-text-labels-fallback.js",
      "drawio_svg_html_text_labels_fallback.js",
    ),
    drawioFragment("drawio-svg-html-tables.js", "drawio_svg_html_tables.js"),
    drawioFragment("drawio-svg-text-baseline.js", "drawio_svg_text_baseline.js"),
    drawioFragment("drawio-svg-foreign-object.js", "drawio_svg_foreign_object.js"),
    drawioFragment("drawio-svg-geometry.js", "drawio_svg_geometry.js"),
    drawioFragment("drawio-svg-fonts.js", "drawio_svg_fonts.js"),
    drawioFragment("drawio-svg-comment-artifacts.js", "drawio_svg_comment_artifacts.js"),
    drawioFragment("drawio-svg-postprocess.js", "drawio_svg_postprocess.js"),
    drawioFragment("drawio-svg-postprocess-page.js", "drawio_svg_postprocess_page.js"),
    drawioFragment(
      "drawio-svg-postprocess-source-labels.js",
      "drawio_svg_postprocess_source_labels.js",
    ),
    drawioFragment(
      "drawio-svg-postprocess-theme-canvas.js",
      "drawio_svg_postprocess_theme_canvas.js",
    ),
    drawioFragment("drawio-svg-postprocess-html-text.js", "drawio_svg_postprocess_html_text.js"),
    RuntimeFragmentFactory.transformed(
      "render-drawio.js",
      `${DRAWIO_JS_RUNTIME}/render_drawio.js`,
      "drawio-render-without-auto-call",
    ),
  ];
}

function drawioFragment(label: string, fileName: string): RuntimeFragment {
  return RuntimeFragmentFactory.verbatim(label, `${DRAWIO_JS_RUNTIME}/${fileName}`);
}

const DRAWIO_RUNTIME_ENTRYPOINT = `
globalThis["katanaRunDrawioRuntime"] = function katanaRunDrawioRuntime() {
  katanaInstallDrawioRuntimeAdapter();
  return katanaRenderDrawioSvg();
};
`;
