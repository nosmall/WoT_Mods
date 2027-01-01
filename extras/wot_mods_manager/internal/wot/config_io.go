package wot

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"wot-mods-manager/internal/core"
)

// LoadModConfig reads a mod's config.json from %APPDATA% (falling back to the
// legacy mods/configs/nosmall/<slug>/ location) and pairs it with either the
// declared manifest schema or a best-effort inferred schema.
func LoadModConfig(
	wotDir, modID, slug, modName string,
	schema *core.ConfigSchema,
	schemaSource string,
	gameRunning bool,
) (core.ModConfigPayload, error) {
	if err := core.ValidateSafeFilename(slug); err != nil {
		return core.ModConfigPayload{}, err
	}
	appDir, legacyDir := ResolveModConfigPaths(wotDir, slug)
	appFile := ""
	if appDir != "" {
		appFile = filepath.Join(appDir, "config.json")
	}
	legacyFile := ""
	if legacyDir != "" {
		legacyFile = filepath.Join(legacyDir, "config.json")
	}

	payload := core.ModConfigPayload{
		ModID:       modID,
		Slug:        slug,
		ModName:     modName,
		ConfigPath:  appFile,
		GameRunning: gameRunning,
		Values:      make(map[string]any),
	}

	var data map[string]any
	if appFile != "" && fileExists(appFile) {
		payload.ExistsOnDisk = true
		data, _ = readJSONObject(appFile)
	} else if legacyFile != "" && fileExists(legacyFile) {
		payload.ExistsOnDisk = true
		payload.MigratedFromLegacy = true
		if payload.ConfigPath == "" {
			payload.ConfigPath = legacyFile
		}
		data, _ = readJSONObject(legacyFile)
	}
	if data == nil {
		data = make(map[string]any)
	}

	if schema != nil && len(schema.Sections) > 0 {
		payload.Schema = *schema
		if strings.TrimSpace(schemaSource) != "" {
			payload.SchemaSource = schemaSource
		} else {
			payload.SchemaSource = "manifest"
		}
	} else {
		payload.Schema = inferSchemaFromJSON(data)
		payload.SchemaSource = "inferred"
	}

	for _, sec := range payload.Schema.Sections {
		for _, field := range sec.Fields {
			key := core.FieldKey(field.Path)
			if val, ok := getNestedValue(data, field.Path); ok {
				payload.Values[key] = val
			} else if field.Default != nil {
				payload.Values[key] = field.Default
			}
		}
	}
	return payload, nil
}

// SaveModConfig validates updates against schema, preserves _comments and any
// unknown keys, and atomically writes %APPDATA%\...\mods\nosmall\<slug>\config.json.
func SaveModConfig(
	wotDir, slug string,
	schema *core.ConfigSchema,
	updates map[string]any,
	gameRunning bool,
) (string, error) {
	if gameRunning {
		return "", ErrGameRunning
	}
	if err := core.ValidateSafeFilename(slug); err != nil {
		return "", err
	}
	appDir, legacyDir := ResolveModConfigPaths(wotDir, slug)
	if appDir == "" {
		return "", errors.New("could not resolve %APPDATA% config directory")
	}
	if appBase := filepath.Dir(appDir); filepath.Base(appBase) != "nosmall" {
		return "", errors.New("refusing unexpected config directory layout")
	}
	targetFile := filepath.Join(appDir, "config.json")
	if err := core.ValidatePathWithin(appDir, targetFile); err != nil {
		return "", err
	}

	data := make(map[string]any)
	if fileExists(targetFile) {
		if existing, err := readJSONObject(targetFile); err == nil {
			data = existing
		}
	} else if legacyDir != "" {
		legacyFile := filepath.Join(legacyDir, "config.json")
		if fileExists(legacyFile) {
			if existing, err := readJSONObject(legacyFile); err == nil {
				data = existing
			}
		}
	}

	effective := schema
	if effective == nil || len(effective.Sections) == 0 {
		inf := inferSchemaFromJSON(data)
		effective = &inf
	}
	// On a clean install (no existing config.json yet), seed all schema defaults
	// before applying user updates so the created file is complete immediately.
	if len(data) == 0 && schema != nil && len(schema.Sections) > 0 {
		for _, sec := range schema.Sections {
			for _, f := range sec.Fields {
				if f.Default != nil {
					setNestedValue(data, f.Path, f.Default)
				}
			}
		}
	}
	fieldsByKey := make(map[string]core.ConfigField)
	for _, sec := range effective.Sections {
		for _, f := range sec.Fields {
			fieldsByKey[core.FieldKey(f.Path)] = f
		}
	}

	for key, rawVal := range updates {
		field, ok := fieldsByKey[key]
		if !ok {
			continue
		}
		validated, err := core.ValidateConfigValue(field, rawVal)
		if err != nil {
			return "", err
		}
		setNestedValue(data, field.Path, validated)
	}

	if err := writeJSONObjectAtomic(targetFile, data); err != nil {
		return "", err
	}
	return targetFile, nil
}

// ResetModConfig restores all declared schema fields to their defaults while
// preserving _comments and any extra keys already on disk.
func ResetModConfig(
	wotDir, slug string,
	schema *core.ConfigSchema,
	gameRunning bool,
) (string, error) {
	if schema == nil || len(schema.Sections) == 0 {
		return "", errors.New("cannot reset config without a declared schema")
	}
	defaults := make(map[string]any)
	for _, sec := range schema.Sections {
		for _, f := range sec.Fields {
			defaults[core.FieldKey(f.Path)] = f.Default
		}
	}
	return SaveModConfig(wotDir, slug, schema, defaults, gameRunning)
}

func inferSchemaFromJSON(data map[string]any) core.ConfigSchema {
	var comments map[string]any
	if c, ok := data["_comments"].(map[string]any); ok {
		comments = c
	}

	generalFields := make([]core.ConfigField, 0)
	nestedSections := make([]core.ConfigSection, 0)

	keys := sortedKeys(data)
	for _, k := range keys {
		if k == "_comments" {
			continue
		}
		val := data[k]
		if sub, isObj := val.(map[string]any); isObj {
			var subComments map[string]any
			if comments != nil {
				subComments, _ = comments[k].(map[string]any)
			}
			sec := core.ConfigSection{
				ID:      k,
				TitleCS: k,
				TitleEN: k,
				Fields:  make([]core.ConfigField, 0),
			}
			for _, sk := range sortedKeys(sub) {
				if sk == "_comments" {
					continue
				}
				if f, ok := inferField([]string{k, sk}, sk, sub[sk], lookupComment(subComments, sk)); ok {
					sec.Fields = append(sec.Fields, f)
				}
			}
			if len(sec.Fields) > 0 {
				nestedSections = append(nestedSections, sec)
			}
		} else {
			if f, ok := inferField([]string{k}, k, val, lookupComment(comments, k)); ok {
				generalFields = append(generalFields, f)
			}
		}
	}

	sections := make([]core.ConfigSection, 0, len(nestedSections)+1)
	if len(generalFields) > 0 {
		sections = append(sections, core.ConfigSection{
			ID:      "general",
			TitleCS: "Obecné",
			TitleEN: "General",
			Fields:  generalFields,
		})
	}
	sections = append(sections, nestedSections...)
	return core.ConfigSchema{SchemaVersion: 1, Sections: sections}
}

func inferField(path []string, label string, val any, help string) (core.ConfigField, bool) {
	switch v := val.(type) {
	case bool:
		return core.ConfigField{Path: path, Type: "bool", Default: v, LabelCS: label, LabelEN: label, HelpCS: help, HelpEN: help}, true
	case float64:
		return core.ConfigField{Path: path, Type: "number", Default: v, LabelCS: label, LabelEN: label, HelpCS: help, HelpEN: help}, true
	case string:
		return core.ConfigField{Path: path, Type: "hotkey", Default: v, LabelCS: label, LabelEN: label, HelpCS: help, HelpEN: help}, true
	default:
		return core.ConfigField{}, false
	}
}

func lookupComment(comments map[string]any, key string) string {
	if comments == nil {
		return ""
	}
	s, _ := comments[key].(string)
	return strings.TrimSpace(s)
}

func sortedKeys(m map[string]any) []string {
	keys := make([]string, 0, len(m))
	for k := range m {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	return keys
}

func getNestedValue(root map[string]any, path []string) (any, bool) {
	var cur any = root
	for _, seg := range path {
		m, ok := cur.(map[string]any)
		if !ok {
			return nil, false
		}
		v, exists := m[seg]
		if !exists {
			return nil, false
		}
		cur = v
	}
	return cur, true
}

func setNestedValue(root map[string]any, path []string, val any) {
	cur := root
	for i := 0; i < len(path)-1; i++ {
		seg := path[i]
		next, ok := cur[seg].(map[string]any)
		if !ok {
			next = make(map[string]any)
			cur[seg] = next
		}
		cur = next
	}
	cur[path[len(path)-1]] = val
}

func readJSONObject(path string) (map[string]any, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var obj map[string]any
	if err := json.Unmarshal(raw, &obj); err != nil {
		return nil, fmt.Errorf("parse %s: %w", path, err)
	}
	if obj == nil {
		obj = make(map[string]any)
	}
	return obj, nil
}

func writeJSONObjectAtomic(targetPath string, data map[string]any) error {
	dir := filepath.Dir(targetPath)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	encoded, err := json.MarshalIndent(data, "", "  ")
	if err != nil {
		return err
	}
	encoded = append(encoded, '\n')
	tmp, err := os.CreateTemp(dir, ".wotmm-cfg-*")
	if err != nil {
		return err
	}
	tmpName := tmp.Name()
	cleanup := true
	defer func() {
		if cleanup {
			_ = os.Remove(tmpName)
		}
	}()
	if _, err := tmp.Write(encoded); err != nil {
		_ = tmp.Close()
		return err
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	if err := os.Rename(tmpName, targetPath); err != nil {
		return err
	}
	cleanup = false
	return nil
}
