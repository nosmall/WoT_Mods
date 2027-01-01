//go:build !windows

package main

import (
	"fmt"
	"os"
)

func main() {
	fmt.Fprintln(os.Stderr, "WoT Mods Manager GUI is supported only on Windows.")
	os.Exit(1)
}
