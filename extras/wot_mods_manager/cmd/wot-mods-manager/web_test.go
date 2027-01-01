package main

import (
	"strings"
	"testing"
)

func TestBundledHTMLOfflineAndClean(t *testing.T) {
	html, err := bundledHTML()
	if err != nil {
		t.Fatalf("bundledHTML failed: %v", err)
	}
	if strings.Contains(html, "/*__STYLE__*/") || strings.Contains(html, "/*__SCRIPT__*/") {
		t.Fatal("bundle placeholders were not replaced")
	}
	cleaned := strings.ReplaceAll(strings.ToLower(html), "http://www.w3.org/2000/svg", "")
	for _, forbidden := range []string{"https://", "http://", "cdn.", "fonts.googleapis"} {
		if strings.Contains(cleaned, forbidden) {
			t.Fatalf("embedded UI must not reference external URL %q", forbidden)
		}
	}
	if !strings.Contains(html, "default-src 'none'") {
		t.Fatal("missing strict Content-Security-Policy")
	}
}
