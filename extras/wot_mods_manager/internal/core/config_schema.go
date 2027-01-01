package core

import (
	"fmt"
	"math"
	"regexp"
	"strings"
)

var hotkeyTokenRe = regexp.MustCompile(`^[A-Z0-9_]+$`)

// ConfigSchema declares the editable settings structure for a mod.
type ConfigSchema struct {
	SchemaVersion int             `json:"schema_version"`
	Sections      []ConfigSection `json:"sections"`
}

// ConfigSection groups related settings inside the editor modal.
type ConfigSection struct {
	ID      string        `json:"id"`
	TitleCS string        `json:"title_cs"`
	TitleEN string        `json:"title_en"`
	Fields  []ConfigField `json:"fields"`
}

// ConfigOption defines one allowed choice for a "select" field.
type ConfigOption struct {
	Value   string `json:"value"`
	LabelCS string `json:"label_cs"`
	LabelEN string `json:"label_en"`
}

// ConfigField describes one editable setting mapped to a nested JSON key path.
type ConfigField struct {
	Path    []string       `json:"path"`
	Type    string         `json:"type"` // "bool" | "select" | "number" | "integer" | "hotkey"
	Default any            `json:"default"`
	Min     *float64       `json:"min,omitempty"`
	Max     *float64       `json:"max,omitempty"`
	Step    *float64       `json:"step,omitempty"`
	Unit    string         `json:"unit,omitempty"`
	LabelCS string         `json:"label_cs"`
	LabelEN string         `json:"label_en"`
	HelpCS  string         `json:"help_cs,omitempty"`
	HelpEN  string         `json:"help_en,omitempty"`
	Options []ConfigOption `json:"options,omitempty"`
}

// ModConfigPayload is sent to the UI when opening a mod's settings editor.
type ModConfigPayload struct {
	ModID              string         `json:"mod_id"`
	Slug               string         `json:"slug"`
	ModName            string         `json:"mod_name"`
	ConfigPath         string         `json:"config_path"`
	ExistsOnDisk       bool           `json:"exists_on_disk"`
	MigratedFromLegacy bool           `json:"migrated_from_legacy"`
	SchemaSource       string         `json:"schema_source"` // "manifest" | "inferred"
	GameRunning        bool           `json:"game_running"`
	Schema             ConfigSchema   `json:"schema"`
	Values             map[string]any `json:"values"`
}

// FieldKey joins a JSON key path using dots (e.g. "collectors.clan_supply").
func FieldKey(path []string) string {
	return strings.Join(path, ".")
}

// ValidateConfigValue validates and normalizes a raw user value against field metadata.
func ValidateConfigValue(field ConfigField, raw any) (any, error) {
	key := FieldKey(field.Path)
	switch field.Type {
	case "bool":
		b, ok := raw.(bool)
		if !ok {
			return nil, fmt.Errorf("%s: expected boolean", key)
		}
		return b, nil
	case "select":
		s, ok := raw.(string)
		if !ok {
			return nil, fmt.Errorf("%s: expected string choice", key)
		}
		for _, opt := range field.Options {
			if opt.Value == s {
				return s, nil
			}
		}
		return nil, fmt.Errorf("%s: unsupported option %q", key, s)
	case "number":
		f, ok := toFloat64(raw)
		if !ok || math.IsNaN(f) || math.IsInf(f, 0) {
			return nil, fmt.Errorf("%s: expected valid number", key)
		}
		if field.Min != nil && f < *field.Min {
			return nil, fmt.Errorf("%s: value %.2f is below minimum %.2f", key, f, *field.Min)
		}
		if field.Max != nil && f > *field.Max {
			return nil, fmt.Errorf("%s: value %.2f exceeds maximum %.2f", key, f, *field.Max)
		}
		return f, nil
	case "integer":
		f, ok := toFloat64(raw)
		if !ok || math.IsNaN(f) || math.IsInf(f, 0) {
			return nil, fmt.Errorf("%s: expected valid integer", key)
		}
		n := math.Round(f)
		if field.Min != nil && n < *field.Min {
			return nil, fmt.Errorf("%s: value %.0f is below minimum %.0f", key, n, *field.Min)
		}
		if field.Max != nil && n > *field.Max {
			return nil, fmt.Errorf("%s: value %.0f exceeds maximum %.0f", key, n, *field.Max)
		}
		return int(n), nil
	case "hotkey":
		s, ok := raw.(string)
		if !ok {
			return nil, fmt.Errorf("%s: expected hotkey string", key)
		}
		norm := strings.ToUpper(strings.TrimSpace(s))
		if norm == "" {
			return "", nil
		}
		parts := strings.Split(norm, "+")
		if len(parts) > 4 {
			return nil, fmt.Errorf("%s: too many keys in hotkey %q", key, norm)
		}
		for i, p := range parts {
			p = strings.TrimSpace(p)
			if p == "" || !hotkeyTokenRe.MatchString(p) {
				return nil, fmt.Errorf("%s: invalid hotkey token %q", key, p)
			}
			parts[i] = p
		}
		return strings.Join(parts, "+"), nil
	default:
		return nil, fmt.Errorf("%s: unsupported field type %q", key, field.Type)
	}
}

func toFloat64(v any) (float64, bool) {
	switch x := v.(type) {
	case float64:
		return x, true
	case float32:
		return float64(x), true
	case int:
		return float64(x), true
	case int64:
		return float64(x), true
	default:
		return 0, false
	}
}
