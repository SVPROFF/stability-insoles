' Создание ярлыков на рабочем столе для врача
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

folder = fso.GetParentFolderName(WScript.ScriptFullName)
desktop = sh.SpecialFolders("Desktop")

' Ярлык 1: Конфигуратор стелек
target1 = folder & "\1-Запустить_конфигуратор (в окне).vbs"
If fso.FileExists(target1) Then
  Set lnk1 = sh.CreateShortcut(desktop & "\Конфигуратор стелек (Стабильность).lnk")
  lnk1.TargetPath = target1
  lnk1.WorkingDirectory = folder
  lnk1.IconLocation = "shell32.dll, 13"
  lnk1.Description = "Стабильность — конфигуратор индивидуальных стелек"
  lnk1.Save
End If

' Ярлык 2: Полная программа
target2 = folder & "\InsoleForge.App.exe"
If fso.FileExists(target2) Then
  Set lnk2 = sh.CreateShortcut(desktop & "\InsoleForge (Ортопедия).lnk")
  lnk2.TargetPath = target2
  lnk2.WorkingDirectory = folder
  lnk2.IconLocation = target2 & ", 0"
  lnk2.Description = "InsoleForge — программа для моделирования стелек по фото и сканам"
  lnk2.Save
End If

MsgBox "Готово! На рабочем столе созданы ярлыки для быстрого запуска программы.", vbInformation, "Стабильность"
