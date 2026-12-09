"""Windows render endpoints. No mixer/session enumeration or microphone controls."""
from pycaw.pycaw import AudioUtilities
from pycaw.constants import ERole

class AudioController:
    def __init__(self,flow=0):
        if flow not in (0,1):raise ValueError('Expected render or capture endpoint')
        self.flow=flow
        self.outputs=[]
        self.default=''
        self.error=''

    def refresh(self):
        self.error=''
        try:
            devices=AudioUtilities.GetAllDevices(data_flow=self.flow,device_state=1)
            self.outputs=[{'id':d.id,'name':d.FriendlyName or 'Аудиоустройство'} for d in devices]
            try:self.default=AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(self.flow,1).GetId()
            except Exception:self.default=''
        except Exception:
            self.outputs=[]
            self.error='Не удалось получить устройства Windows'

    def select_output(self, device_id, communications=False):
        if device_id not in {d['id'] for d in self.outputs}:
            self.error = 'Устройство отключено — обновите список'
            return False
        roles = [ERole.eConsole, ERole.eMultimedia]
        if communications:
            roles.append(ERole.eCommunications)
        try:
            # Snapshot each role so a partial failure can restore only roles changed here.
            enumerator = AudioUtilities.GetDeviceEnumerator()
            before = {role: enumerator.GetDefaultAudioEndpoint(self.flow, role.value).GetId() for role in roles}
            changed = []
            try:
                for role in roles:
                    AudioUtilities.SetDefaultDevice(device_id, roles=[role])
                    changed.append(role)
            except Exception:
                for role in changed:
                    try: AudioUtilities.SetDefaultDevice(before[role], roles=[role])
                    except Exception: pass
                raise
            self.default = device_id
            self.error = ''
            return True
        except Exception:
            self.error = 'Windows не разрешила переключить выход'
            return False

    def close(self):
        self.outputs.clear()
        self.default=''
