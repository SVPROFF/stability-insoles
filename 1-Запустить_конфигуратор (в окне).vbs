' Стабильность — запуск оконного конфигуратора для врача
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

folder = fso.GetParentFolderName(WScript.ScriptFullName)
html = folder & "\StabilityConfigurator.html"

If Not fso.FileExists(html) Then
  MsgBox "Не найден файл StabilityConfigurator.html в папке программы.", vbExclamation, "Стабильность"
  WScript.Quit 1
End If

url = "file:///" & Replace(html, "\", "/")

' Поиск Edge или Chrome для запуска в режиме отдельного приложения
candidates = Array( _
  sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%") & "\Microsoft\Edge\Application\msedge.exe", _
  sh.ExpandEnvironmentStrings("%ProgramFiles%") & "\Microsoft\Edge\Application\msedge.exe", _
  sh.ExpandEnvironmentStrings("%ProgramFiles%") & "\Google\Chrome\Application\chrome.exe", _
  sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%") & "\Google\Chrome\Application\chrome.exe", _
  sh.ExpandEnvironmentStrings("%LocalAppData%") & "\Google\Chrome\Application\chrome.exe")

exe = ""
For Each c In candidates
  If fso.FileExists(c) Then
    exe = c
    Exit For
  End If
Next

If exe <> "" Then
  sh.Run """" & exe & """ --app=""" & url & """ --window-size=1240,960", 1, False
Else
  sh.Run """" & html & """", 1, False
End If
