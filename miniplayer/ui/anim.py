"""Анимации: сглаживание, не зависящее от частоты кадров, и пружина."""
import math

_dt = 0.016


def set_dt(dt, profile='smooth'):
    global _dt
    _dt = dt * {'smooth':1.,'spring':1.15,'minimal':2.8}.get(profile,1.)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp_to(cur, target, speed):
    return cur + (target - cur) * (1 - math.exp(-speed * _dt))


def decay(value, speed):
    return value * math.exp(-_dt * speed)


def spring(x, v, target, w0):
    """Критически демпфированная пружина (без перелёта), значение держится в 0..1."""
    # Exact critically damped solution: a delayed frame cannot destabilize it.
    displacement = x - target
    coefficient = v + w0 * displacement
    attenuation = math.exp(-w0 * _dt)
    x = target + (displacement + coefficient * _dt) * attenuation
    v = (v - w0 * coefficient * _dt) * attenuation
    if x < 0.0:
        x, v = 0.0, 0.0
    elif x > 1.0:
        x, v = 1.0, 0.0
    if abs(target - x) < 0.0007 and abs(v) < 0.02:
        x, v = target, 0.0
    return x, v


class InteractionMotion:
    """Finite interaction transitions. Idle objects allocate no animations/timers."""
    def __init__(self):
        self.origins={};self.effect='press';self.speed=1.;self.hovered={};self.pulses={};self.view=None;self.reveal=1.;self.profile='smooth'
    def trigger(self,key,point=None):
        if key and self.effect != "none":
            self.pulses[key]=0.;self.origins[key]=point
    def configure(self,cfg):
        effect = cfg.get("button_effect", "press")
        if effect != self.effect:
            self.pulses.clear()
            self.origins.clear()
            self.effect = effect
        self.speed=max(.5,min(2.,cfg.get("effect_speed",100)/100))
    def level(self,key):return self.hovered.get(key,0.)
    def pulse(self,key):
        age=self.pulses.get(key)
        if age is None or self.effect=='none':return 0.
        t=age/.32
        return math.cos(t*math.pi*3)*math.exp(-t*4)*(1-t) if self.effect=='bounce' else (1-t)**3
    def step(self,dt,hover,view,profile):
        dt=max(0.,dt)*self.speed
        self.profile=profile if profile in ('smooth','spring','minimal') else 'smooth'
        changed=False
        if self.view!=view:
            self.view=view;self.reveal=0.;changed=True
        duration={'smooth':.18,'spring':.24,'minimal':.07}[self.profile]
        if self.reveal<1:
            self.reveal=min(1.,self.reveal+max(0.,dt)/duration);changed=True
        factor=1-math.exp(-max(0.,dt)*(28 if self.profile=='minimal' else 17))
        for key in set(self.hovered)|({hover} if hover else set()):
            current=self.hovered.get(key,0.);goal=float(key==hover)
            value=goal if self.effect=="none" else current+(goal-current)*factor
            if abs(value-goal)<.003:value=goal
            changed=changed or value!=current
            if value:self.hovered[key]=value
            else:self.hovered.pop(key,None)
        for key,age in list(self.pulses.items()):
            if age+dt>=.32:self.pulses.pop(key);self.origins.pop(key,None)
            else:self.pulses[key]=age+dt
            changed=True
        return changed
