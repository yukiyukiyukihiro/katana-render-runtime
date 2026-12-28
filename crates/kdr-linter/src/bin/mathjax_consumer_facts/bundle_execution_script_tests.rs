pub(super) const BUNDLE_EXECUTION_MUTATIONS: &[(&str, &str, &str)] = &[
    (
        "            DiagramRuntimeScript::borrowed(\"mathjax-runtime.min.js\", runtime_source),\n            DiagramRuntimeScript::owned(\n                \"render-mathjax.js\",\n                format!(\"katanaRunMathJaxRuntime({request_json});\"),\n            ),",
        "            DiagramRuntimeScript::owned(\n                \"render-mathjax.js\",\n                format!(\"katanaRunMathJaxRuntime({request_json});\"),\n            ),\n            DiagramRuntimeScript::borrowed(\"mathjax-runtime.min.js\", runtime_source),",
        "script-order:callee",
    ),
    (
        "katanaRunMathJaxRuntime({request_json});",
        "otherGlobal({request_json});",
        "global-invocation:template",
    ),
    (
        "katanaRunMathJaxRuntime({request_json});",
        "katanaRunMathJaxRuntime();",
        "global-invocation:template",
    ),
    (
        "format!(\"katanaRunMathJaxRuntime({request_json});\")",
        "request_json.to_owned()",
        "global-invocation:format",
    ),
    (
        "format!(\"katanaRunMathJaxRuntime({request_json});\")",
        "concat!(\"katanaRunMathJaxRuntime(\", request_json, \");\")",
        "global-invocation:macro",
    ),
    (
        "format!(\"katanaRunMathJaxRuntime({request_json});\")",
        "format!(\"katanaRunMathJaxRuntime({request_json});\", request_json)",
        "global-invocation:arguments",
    ),
];
