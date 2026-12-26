RUN = 'RUN'
READY = 'READY'
BLOCK = 'BLOCK'
READYS = 'READYS'
BLOCKS = 'BLOCKS'


def describe(value):
    if isinstance(value, Process):
        return value.label()
    if isinstance(value, tuple):
        return ' '.join(describe(x) for x in value)
    if isinstance(value, list):
        if len(value) > 4:
            return '[%d el.]' % len(value)
        return '[' + ', '.join(describe(x) for x in value) + ']'
    if isinstance(value, dict):
        return ' '.join('%s=%s' % (k, describe(v)) for k, v in value.items())
    if isinstance(value, bytes):
        return value.hex().upper()
    if isinstance(value, str):
        return '"%s"' % value.replace('\n', '\\n')
    if value is None:
        return '-'
    return str(value)


class Element:
    def __init__(self, sender, content, receiver=None):
        self.sender = sender
        self.content = content
        self.receiver = receiver


class Process:
    def __init__(self, number, name, priority, parent, data):
        self.id = number
        self.name = name
        self.state = READY
        self.priority = priority
        self.parent = parent
        self.children = []
        self.created = []
        self.held = []
        self.data = data
        self.cpu = {}
        self.program = None
        self.result = None
        self.user_mode = False

    def label(self):
        return '%s#%d' % (self.name, self.id)


class Resource:
    def __init__(self, name, creator, reusable, distributor):
        self.name = name
        self.creator = creator
        self.reusable = reusable
        self.distributor = distributor
        self.elements = []
        self.waiting = []


class Kernel:
    def __init__(self, machine):
        self.machine = machine
        self.cpu = machine.cpu
        self.memory = machine.memory
        self.random = machine.random
        self.processes = []
        self.resources = {}
        self.ready = []
        self.current = None
        self.counter = 0
        self.channel_owner = {}
        self.halted = False
        self.events = []
        self.last_call = None

    def log(self, text):
        self.events.append(text)

    def boot(self, program):
        self.do_create_process(None, 'StartStop', 100, program, None)

    # Vienas modelio žingsnis: arba viena VM komanda vartotojo režimu,
    # arba einamojo proceso programa vykdoma iki kito kreipinio į primityvą.
    def step(self):
        self.events = []
        p = self.current
        if p.user_mode:
            text = self.cpu.user_step()
            if self.cpu.MODE == 1:
                p.user_mode = False
            self.log('    VM %s: %s' % (p.label(), text))
            self.last_call = 'user'
            return self.events
        call = p.program.send(p.result)
        p.result = None
        self.last_call = call[0]
        getattr(self, 'do_' + call[0])(p, *call[1:])
        return self.events

    # Sistema neturi darbo, kai Idle ką tik nerado baigusių kanalų,
    # o jo niekas neišstūmė (išstumti gali tik klaviatūros įvestis).
    def is_waiting(self):
        return self.halted or (self.current.name == 'Idle' and self.last_call == 'idle'
                               and self.cpu.IOI == 0)

    # --- procesų primityvai ---

    def do_create_process(self, p, name, priority, program, data):
        self.counter += 1
        child = Process(self.counter, name, priority, p, data)
        if name.startswith('VirtualMachine'):
            child.cpu = data
        child.program = program(self, child)
        self.processes.append(child)
        self.ready.append(child)
        if p is not None:
            p.children.append(child)
            p.result = child
            self.log('%s: Kurti procesą %s (prioritetas %d)' % (p.label(), child.label(), priority))
        self.schedule()

    def do_destroy_process(self, p, target):
        self.log('%s: Naikinti procesą %s' % (p.label(), target.label()))
        self.destroy(target)
        self.schedule()

    def destroy(self, target):
        for child in list(target.children):
            self.destroy(child)
        for res in list(target.created):
            self.remove_resource(res)
        returned = set()
        for res, element in target.held:
            if res.name in self.resources:
                res.elements.append(element)
                returned.add(res)
        target.held = []
        for res in self.resources.values():
            res.waiting = [w for w in res.waiting if w[0] is not target]
        if target in self.ready:
            self.ready.remove(target)
        if target.parent is not None:
            target.parent.children.remove(target)
        self.processes.remove(target)
        target.program.close()
        if self.current is target:
            self.current = None
        for res in returned:
            self.distribute(res)

    def do_stop(self, p, target):
        if target.state in (READY, RUN):
            if target in self.ready:
                self.ready.remove(target)
            target.state = READYS
        elif target.state == BLOCK:
            target.state = BLOCKS
        self.log('%s: Stabdyti procesą %s -> %s' % (p.label(), target.label(), target.state))
        self.schedule()

    def do_activate(self, p, target):
        if target.state == READYS:
            target.state = READY
            self.ready.append(target)
        elif target.state == BLOCKS:
            target.state = BLOCK
        self.log('%s: Aktyvuoti procesą %s -> %s' % (p.label(), target.label(), target.state))
        self.schedule()

    # --- resursų primityvai ---

    def do_create_resource(self, p, name, reusable, items, distributor):
        res = Resource(name, p, reusable, getattr(self, 'distribute_' + distributor))
        for item in items:
            res.elements.append(Element(p, item))
        self.resources[name] = res
        p.created.append(res)
        self.log('%s: Kurti resursą "%s" (elementų: %d)' % (p.label(), name, len(items)))

    def do_destroy_resource(self, p, name):
        self.log('%s: Naikinti resursą "%s"' % (p.label(), name))
        self.remove_resource(self.resources[name])
        self.schedule()

    def remove_resource(self, res):
        for proc, count in list(res.waiting):
            self.give(res, proc, [])
        del self.resources[res.name]
        res.creator.created.remove(res)

    def do_request(self, p, name, count=1):
        res = self.resources[name]
        res.waiting.append([p, count])
        self.distribute(res)
        if [p, count] in res.waiting:
            p.state = BLOCK
            self.log('%s: Prašyti resurso "%s" (%d) -> BLOCK' % (p.label(), name, count))
        else:
            self.log('%s: Prašyti resurso "%s" (%d) -> gavo %s'
                     % (p.label(), name, count, describe([e.content for e in p.result])))
        self.schedule()

    def do_release(self, p, name, contents, receiver=None):
        res = self.resources[name]
        for content in contents:
            res.elements.append(Element(p, content, receiver))
            p.held = [h for h in p.held if not (h[0] is res and h[1].content == content)]
        to = ' -> %s' % receiver.label() if receiver is not None else ''
        self.log('%s: Atlaisvinti resursą "%s" %s%s' % (p.label(), name, describe(contents), to))
        self.distribute(res)
        self.schedule()

    def model_release(self, name, content):
        res = self.resources[name]
        res.elements.append(Element(None, content))
        self.log('modelis: Atlaisvinti resursą "%s"' % name)
        self.distribute(res)
        if not self.current.user_mode:
            self.schedule()

    # --- kiti kreipiniai ---

    def do_user(self, p):
        self.cpu.iret()
        p.user_mode = True
        self.log('%s: IRET -> vartotojo režimas (IC=%02X, TI=%d)' % (p.label(), self.cpu.IC, self.cpu.TI))

    def do_idle(self, p):
        self.log('%s: RI - kanalai nebaigė darbo, laukiama' % p.label())

    def do_halt(self, p):
        self.log('%s: RM sustabdyta' % p.label())
        self.halted = True

    # --- paskirstytojai ---

    def give(self, res, proc, elements):
        res.waiting = [w for w in res.waiting if w[0] is not proc]
        proc.result = elements
        if res.reusable:
            proc.held += [(res, e) for e in elements]
        if proc.state == BLOCK:
            proc.state = READY
            self.ready.append(proc)
        elif proc.state == BLOCKS:
            proc.state = READYS

    def matching(self, res, proc, count):
        found = [e for e in res.elements if e.receiver is None or e.receiver is proc]
        return found[:count]

    def distribute(self, res):
        res.distributor(res)

    def distribute_standard(self, res):
        for proc, count in list(res.waiting):
            found = self.matching(res, proc, count)
            if len(found) == count:
                for e in found:
                    res.elements.remove(e)
                self.give(res, proc, found)

    def distribute_supervisor_memory(self, res):
        for proc, count in list(res.waiting):
            if len(res.elements) < count:
                break
            found = res.elements[:count]
            res.elements = res.elements[count:]
            self.give(res, proc, found)

    def distribute_user_memory(self, res):
        for proc, count in list(res.waiting):
            if len(res.elements) < count:
                self.give(res, proc, [])
                continue
            found = self.random.sample(res.elements, count)
            for e in found:
                res.elements.remove(e)
            self.give(res, proc, found)

    def distribute_input_line(self, res):
        while res.elements and res.waiting:
            chosen = res.waiting[0][0]
            for proc, count in res.waiting:
                if proc.name.startswith('JobGovernor'):
                    chosen = proc
                    break
            self.give(res, chosen, [res.elements.pop(0)])

    # --- planuotojas ---

    def schedule(self):
        old = self.current
        if old is not None and old.state == RUN:
            old.state = READY
            self.ready.append(old)
        best = self.ready[0]
        for proc in self.ready:
            if proc.priority > best.priority:
                best = proc
        self.ready.remove(best)
        best.state = RUN
        self.current = best
        if best is not old:
            self.log('    planuotojas: procesorius -> %s' % best.label())
