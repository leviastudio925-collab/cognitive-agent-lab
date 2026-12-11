"""Allow the local WebView2 profile to enumerate devices without opening one."""
def configure_device_access(window):
    def device_access(kind):
        from System import Action
        from System.Windows.Forms import DialogResult, MessageBox, MessageBoxButtons, MessageBoxIcon
        from Microsoft.Web.WebView2.Core import CoreWebView2PermissionKind as Kind
        from Microsoft.Web.WebView2.Core import CoreWebView2PermissionState as State

        requested = {'audio': [Kind.Microphone], 'video': [Kind.Camera],
                     'all': [Kind.Microphone, Kind.Camera], 'reset': [Kind.Microphone, Kind.Camera]}
        if kind not in requested:
            return False
        origin = 'http://127.0.0.1:8765'
        tasks = []
        def apply():
            core = window.native.webview.CoreWebView2
            if not str(core.Source).startswith(origin + '/'):
                return
            state = State.Default
            if kind != 'reset':
                names = {'audio':'麦克风', 'video':'摄像机', 'all':'麦克风和摄像机'}
                message = f'允许本地工作台使用{names[kind]}并记住授权？设备列表会立即更新。点击录音或开启预览时才开始采集。'
                if MessageBox.Show(window.native, message, '工作台设备权限', MessageBoxButtons.YesNo,
                                   MessageBoxIcon.Question) != DialogResult.Yes:
                    return
                state = State.Allow
            for permission in requested[kind]:
                tasks.append(core.Profile.SetPermissionStateAsync(permission, origin, state))
        window.native.Invoke(Action(apply))
        return bool(tasks) and all(task.Wait(5000) for task in tasks)

    window.expose(device_access)
