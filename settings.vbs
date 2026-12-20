' Opens the Usage Rings settings menu (starts the rings first if they are not running). Start-menu shortcut target.
Set s = CreateObject("WScript.Shell")
d = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
s.CurrentDirectory = d
s.Run "pythonw.exe """ & d & "\rings.py"" --settings", 0, False
