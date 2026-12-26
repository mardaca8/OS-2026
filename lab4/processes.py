from cpu import SAVE_AREA, PI_TEXT, AddressError, translate, is_valid_command
from devices import MEMORY, DISK, KEYBOARD, SCREEN
from memory import int_to_word, text_to_word

QUANTUM = 10
INT_AREA = 0x0805
READLINE_XC = 0x0820
PRINTLINE_XC = 0x0824
FILESYSTEM_XC = 0x0828
KEYBOARD_BUFFER = 0x98
SCREEN_BUFFER = 0x99
CATALOG_COPY = 0x9C
USER_BLOCKS = list(range(0x00, 0x80))
SUPERVISOR_BLOCKS = list(range(0xA0, 0xB0))

# vardas, pakartotinio naudojimo, pradiniai elementai, paskirstytojas
RESOURCES = [
    ('OS pabaiga', False, [], 'standard'),
    ('Vartotojo atmintis', True, USER_BLOCKS, 'user_memory'),
    ('Supervizorinė atmintis', True, SUPERVISOR_BLOCKS, 'supervisor_memory'),
    ('Klaviatūros įvestis', False, [], 'standard'),
    ('Įvesta eilutė', False, [], 'input_line'),
    ('Eilutė išvedimui', False, [], 'standard'),
    ('Eilutė išvesta', False, [], 'standard'),
    ('Užduoties užklausa', False, [], 'standard'),
    ('Failo užklausa', False, [], 'standard'),
    ('Failo atsakymas', False, [], 'standard'),
    ('Pertraukimas', False, [], 'standard'),
    ('Pertraukimas JG', False, [], 'standard'),
    ('Vaiko pabaiga', False, [], 'standard'),
    ('Kanalo pabaiga', False, [], 'standard'),
    ('Naikinimo laukimas', False, [], 'standard'),
]


class ProgramError(Exception):
    pass


def request(name, count=1):
    return ('request', name, count)


def release(name, *contents, receiver=None):
    return ('release', name, list(contents), receiver)


def start_channel(k, area, st, src, dt, dst):
    k.memory.write_int(area, st)
    k.memory.write_int(area + 1, src)
    k.memory.write_int(area + 2, dt)
    k.memory.write_int(area + 3, dst)
    k.cpu.xc(area)


def parse_program(text):
    data = []
    code = []
    section = None
    for line in text.split('\n'):
        line = line.lstrip()
        upper = line.upper()
        if upper == '$DATA':
            section = 'data'
        elif upper == '$CODE':
            section = 'code'
        elif section == 'data' and upper.startswith('DW'):
            number = line[2:].strip()
            if number == '':
                number = '0'
            if not number.lstrip('+-').isdigit():
                raise ProgramError('neteisingas skaičius: ' + line)
            data.append(int_to_word(int(number)))
        elif section == 'data' and upper.startswith('DB'):
            if len(line) > 7:
                raise ProgramError('DB tekstas ilgesnis nei 4 simboliai: ' + line)
            data.append(text_to_word(line[3:]))
        elif section == 'code' and is_valid_command(upper.strip()):
            code.append(upper.strip().encode('ascii'))
        else:
            raise ProgramError('neatpažinta eilutė: ' + line)
    if len(data) > 128 or len(code) > 112:
        raise ProgramError('per daug duomenų arba komandų')
    if b'HALT' not in code:
        raise ProgramError('nėra HALT komandos')
    return data, code


def start_stop(k, p):
    for name, reusable, items, distributor in RESOURCES:
        yield ('create_resource', name, reusable, items, distributor)
    for name, priority, program, channel in SYSTEM_PROCESSES:
        proc = yield ('create_process', name, priority, program, None)
        if channel:
            k.channel_owner[channel] = proc
    yield request('OS pabaiga')
    for child in list(p.children):
        yield ('destroy_process', child)
    for res in list(p.created):
        yield ('destroy_resource', res.name)
    yield ('halt',)


def read_line(k, p):
    while True:
        yield request('Klaviatūros įvestis')
        start_channel(k, READLINE_XC, KEYBOARD, 0, MEMORY, KEYBOARD_BUFFER)
        yield request('Kanalo pabaiga')
        line = k.memory.read_block(KEYBOARD_BUFFER).split(b'\0')[0].decode('latin-1').strip()
        if line != '':
            yield release('Įvesta eilutė', line)


def print_line(k, p):
    while True:
        element = (yield request('Eilutė išvedimui'))[0]
        text, confirm = element.content
        data = text.encode('utf-8')
        for i in range(0, len(data), 64):
            k.memory.write_block(SCREEN_BUFFER, data[i:i + 64])
            start_channel(k, PRINTLINE_XC, MEMORY, SCREEN_BUFFER, SCREEN, 0)
            yield request('Kanalo pabaiga')
        if confirm:
            yield release('Eilutė išvesta', None, receiver=element.sender)


def catalog_entry(k, i):
    return CATALOG_COPY * 16 + i * 4


def file_system(k, p):
    while True:
        element = (yield request('Failo užklausa'))[0]
        sender = element.sender
        for i in range(4):
            start_channel(k, FILESYSTEM_XC, DISK, i, MEMORY, CATALOG_COPY + i)
            yield request('Kanalo pabaiga')

        if element.content[0] == 'KATALOGAS':
            names = []
            for i in range(16):
                if k.memory.read_uint(catalog_entry(k, i)) != 0:
                    names.append(k.memory.read_text(catalog_entry(k, i)).strip())
            yield release('Failo atsakymas', ('gerai', names), receiver=sender)
            continue

        name = element.content[1]
        entry = None
        for i in range(16):
            if k.memory.read_text(catalog_entry(k, i)).strip() == name:
                entry = catalog_entry(k, i)
        if entry is None:
            yield release('Failo atsakymas', ('nerastas',), receiver=sender)
            continue
        first = k.memory.read_uint(entry + 1)
        count = k.memory.read_uint(entry + 2)
        length = k.memory.read_uint(entry + 3)
        if count > len(SUPERVISOR_BLOCKS):
            yield release('Failo atsakymas', ('per didelis',), receiver=sender)
            continue

        buffers = [e.content for e in (yield request('Supervizorinė atmintis', count))]
        for i in range(count):
            start_channel(k, FILESYSTEM_XC, DISK, first + i, MEMORY, buffers[i])
            yield request('Kanalo pabaiga')
        yield release('Failo atsakymas', ('gerai', buffers, length), receiver=sender)


def shell(k, p):
    while True:
        line = (yield request('Įvesta eilutė'))[0].content
        words = line.split()
        command = words[0].upper()
        if command == 'RUN' and len(words) == 2:
            params = [int_to_word(0)] * 16
            yield release('Užduoties užklausa', ('KURTI', words[1].upper(), params, None))
        elif command == 'DIR':
            yield release('Failo užklausa', ('KATALOGAS',))
            answer = (yield request('Failo atsakymas'))[0].content
            yield release('Eilutė išvedimui', (' '.join(answer[1]) + '\n', False))
        elif command == 'EXIT':
            yield release('OS pabaiga', None)
        else:
            yield release('Eilutė išvedimui', ('Nežinoma komanda: %s\n' % line, False))


def main_proc(k, p):
    while True:
        task = (yield request('Užduoties užklausa'))[0].content
        if task[0] == 'KURTI':
            name, params, parent = task[1], task[2], task[3]
            data = {'name': name, 'params': params, 'parent': parent}
            yield ('create_process', 'JobGovernor ' + name, 60, job_governor, data)
        else:
            yield ('destroy_process', task[1])


def interrupt(k, p):
    while True:
        info = (yield request('Pertraukimas'))[0].content
        vm = info['vm']
        for bit, channel in ((1, 1), (2, 2), (4, 3)):
            if info['IOI'] & bit:
                yield release('Kanalo pabaiga', channel, receiver=k.channel_owner[channel])
        if info['PI'] != 0 or info['SI'] != 0:
            yield release('Pertraukimas JG', (info['PI'], info['SI']), receiver=vm.parent)
        elif info['TI'] == 0:
            vm.cpu['TI'] = QUANTUM


def idle(k, p):
    while True:
        k.cpu.ri(INT_AREA)
        ioi = k.memory.read_uint(INT_AREA + 2)
        if ioi == 0:
            yield ('idle',)
        for bit, channel in ((1, 1), (2, 2), (4, 3)):
            if ioi & bit:
                yield release('Kanalo pabaiga', channel, receiver=k.channel_owner[channel])


def virtual_machine(k, p):
    names = ['R', 'IC', 'C', 'PTR', 'TI']
    while True:
        for i in range(5):
            k.memory.write_int(SAVE_AREA + i, p.cpu[names[i]])
        yield ('user',)
        for i in range(5):
            p.cpu[names[i]] = k.memory.read_uint(SAVE_AREA + i)
        p.cpu['R'] = k.memory.read_int(SAVE_AREA)
        k.cpu.ri(INT_AREA)
        info = {'vm': p, 'PI': k.memory.read_uint(INT_AREA), 'SI': k.memory.read_uint(INT_AREA + 1),
                'IOI': k.memory.read_uint(INT_AREA + 2), 'TI': p.cpu['TI']}
        yield release('Pertraukimas', info)


def say(text):
    return release('Eilutė išvedimui', (text + '\n', False))


def job_governor(k, p):
    p.vm = None
    p.blocks = []
    result = yield from load_and_serve(k, p)
    if p.vm is not None:
        yield ('destroy_process', p.vm)
    if p.blocks:
        yield release('Vartotojo atmintis', *p.blocks)
    if p.data['parent'] is not None:
        yield release('Vaiko pabaiga', result, receiver=p.data['parent'])
    yield release('Užduoties užklausa', ('BAIGTA', p))
    yield request('Naikinimo laukimas')


def load_and_serve(k, p):
    name = p.data['name']
    yield release('Failo užklausa', ('SKAITYTI', name))
    answer = (yield request('Failo atsakymas'))[0].content
    if answer[0] == 'nerastas':
        yield say('Programa %s nerasta diske' % name)
        return 1
    if answer[0] == 'per didelis':
        yield say('Programa %s per didelė' % name)
        return 1
    buffers, length = answer[1], answer[2]
    text = b''.join(k.memory.read_block(b) for b in buffers)[:length]
    yield release('Supervizorinė atmintis', *buffers)
    try:
        data, code = parse_program(text.decode('latin-1'))
    except ProgramError as error:
        yield say('Programa %s nepaleista: %s' % (name, error))
        return 1

    blocks = yield request('Vartotojo atmintis', 17)
    if not blocks:
        yield say('Nepakanka atminties programai %s' % name)
        return 1
    p.blocks = [e.content for e in blocks]
    table, pages = p.blocks[0], p.blocks[1:]
    for block in p.blocks:
        k.memory.write_block(block, b'')
    for i in range(16):
        k.memory.write_int(table * 16 + i, pages[i])
    for i in range(len(data)):
        k.memory.write_word(pages[i // 16] * 16 + i % 16, data[i])
    for i in range(len(code)):
        k.memory.write_word(pages[8 + i // 16] * 16 + i % 16, code[i])
    for i in range(16):
        k.memory.write_word(pages[15] * 16 + i, p.data['params'][i])
    code_blocks = (len(code) + 15) // 16
    ptr = (code_blocks << 24) | (16 << 16) | ((table // 16) << 8) | (table % 16)
    cpu = {'R': 0, 'IC': 0x80, 'C': 0, 'PTR': ptr, 'TI': QUANTUM}
    p.vm = yield ('create_process', 'VirtualMachine ' + name, 10, virtual_machine, cpu)

    while True:
        pi, si = (yield request('Pertraukimas JG'))[0].content
        yield ('stop', p.vm)
        label = p.vm.label()
        if pi != 0:
            yield say('%s: klaida - %s' % (label, PI_TEXT[pi]))
            return 1
        try:
            address = lambda xy: translate(k.memory, p.vm.cpu['PTR'], xy)
            command = k.memory.read_text(address(p.vm.cpu['IC'] - 1))
            if si == 5:
                return 0
            xy = int(command[2:], 16)
            if si == 1:
                while True:
                    line = (yield request('Įvesta eilutė'))[0].content
                    if line.lstrip('+-').isdigit() and -2 ** 31 <= int(line) < 2 ** 31:
                        break
                    yield say('Įveskite sveikąjį skaičių')
                k.memory.write_int(address(xy), int(line))
            elif si == 2:
                value = k.memory.read_int(address(xy))
                yield release('Eilutė išvedimui', (str(value) + '\n', True))
                yield request('Eilutė išvesta')
            elif si == 3:
                text = read_string(k, address, xy)
                yield release('Eilutė išvedimui', (text, True))
                yield request('Eilutė išvesta')
            elif si == 4:
                child = k.memory.read_text(address(xy)).strip().upper()
                params = [k.memory.read_word(address(0xF0 + i)) for i in range(16)]
                yield release('Užduoties užklausa', ('KURTI', child, params, p))
                p.vm.cpu['R'] = (yield request('Vaiko pabaiga'))[0].content
        except AddressError:
            yield say('%s: klaida - %s' % (label, PI_TEXT[1]))
            return 1
        p.vm.cpu['TI'] = QUANTUM
        yield ('activate', p.vm)


def read_string(k, address, xy):
    text = ''
    while xy <= 0xFF:
        for ch in k.memory.read_text(address(xy)):
            if ch == '$':
                return text
            text += ch
        xy += 1
    raise AddressError('nėra $')


# vardas, prioritetas, programa, valdomas kanalas
SYSTEM_PROCESSES = [
    ('Interrupt', 90, interrupt, None),
    ('ReadLine', 85, read_line, 1),
    ('PrintLine', 85, print_line, 2),
    ('FileSystem', 80, file_system, 3),
    ('Shell', 70, shell, None),
    ('MainProc', 70, main_proc, None),
    ('Idle', 1, idle, None),
]
