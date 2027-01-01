package main

import (
	"embed"
	"fmt"
	"strings"
)

//go:embed web/index.html web/css/base.css web/css/cards.css web/css/overlays.css web/js/i18n.js web/js/core.js web/js/ipc.js web/js/render.js web/js/modals.js web/js/settings_modal.js web/js/boot.js
var webFS embed.FS

var (
	styleFiles = []string{
		"web/css/base.css",
		"web/css/cards.css",
		"web/css/overlays.css",
	}
	scriptFiles = []string{
		"web/js/i18n.js",
		"web/js/core.js",
		"web/js/ipc.js",
		"web/js/render.js",
		"web/js/modals.js",
		"web/js/settings_modal.js",
		"web/js/boot.js",
	}
)

func readBundle(paths []string, sep string) (string, error) {
	parts := make([]string, 0, len(paths))
	for _, p := range paths {
		raw, err := webFS.ReadFile(p)
		if err != nil {
			return "", fmt.Errorf("failed to read embedded asset %s: %w", p, err)
		}
		parts = append(parts, string(raw))
	}
	return strings.Join(parts, sep), nil
}

func bundledHTML() (string, error) {
	htmlBytes, err := webFS.ReadFile("web/index.html")
	if err != nil {
		return "", fmt.Errorf("failed to read index.html: %w", err)
	}
	css, err := readBundle(styleFiles, "\n")
	if err != nil {
		return "", err
	}
	js, err := readBundle(scriptFiles, "\n")
	if err != nil {
		return "", err
	}
	wrappedJS := "(function () {\n\"use strict\";\n" + js + "\n})();\n"
	out := strings.Replace(string(htmlBytes), "/*__STYLE__*/", css, 1)
	out = strings.Replace(out, "/*__SCRIPT__*/", wrappedJS, 1)
	return out, nil
}
