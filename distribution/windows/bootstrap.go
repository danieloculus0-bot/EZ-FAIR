package main

import (
 "bufio"
 "crypto/sha256"
 "embed"
 "fmt"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
)

//go:embed Install-EZ-FAIR.ps1 ezfair_update.py
var payload embed.FS

func run() error {
 if len(os.Args) == 2 && os.Args[1] == "--verify-payload" {
  for _, name := range []string{"Install-EZ-FAIR.ps1", "ezfair_update.py"} {
   data, err := payload.ReadFile(name)
   if err != nil { return err }
   fmt.Printf("%x  %s\n", sha256.Sum256(data), name)
  }
  return nil
 }
 if runtime.GOOS != "windows" || runtime.GOARCH != "amd64" { return fmt.Errorf("this installer requires Windows x64") }
 if len(os.Args) != 1 { return fmt.Errorf("unknown installer argument") }
 fmt.Println("EZ-FAIR | Python desktop bootstrap")
 fmt.Println("Installs the approved Python application without replacing an existing working copy.")
 fmt.Println("Press Enter to install, or close this window to cancel.")
 if _, err := bufio.NewReader(os.Stdin).ReadString('\n'); err != nil { return err }
 dir, err := os.MkdirTemp("", "ezfair-bootstrap-")
 if err != nil { return err }
 defer os.RemoveAll(dir)
 for _, name := range []string{"Install-EZ-FAIR.ps1", "ezfair_update.py"} {
  data, err := payload.ReadFile(name)
  if err != nil { return err }
  if err := os.WriteFile(filepath.Join(dir, name), data, 0600); err != nil { return err }
 }
 systemRoot := os.Getenv("SystemRoot")
 if systemRoot == "" { return fmt.Errorf("Windows SystemRoot not set") }
 ps := filepath.Join(systemRoot, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
 cmd := exec.Command(ps, "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-File", filepath.Join(dir, "Install-EZ-FAIR.ps1"))
 cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
 return cmd.Run()
}
func main() {
 err := run()
 if err != nil { fmt.Fprintln(os.Stderr, "EZ-FAIR installation failed:", err) }
 if runtime.GOOS == "windows" && (len(os.Args) == 1 || os.Args[1] != "--verify-payload") {
  fmt.Println("Press Enter to close.")
  _, _ = bufio.NewReader(os.Stdin).ReadString('\n')
 }
 if err != nil { os.Exit(1) }
}
