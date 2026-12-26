import os
import sys

from kernel import describe
from machine import RealMachine

HELP = """Komandos:
  <tekstas>      eilutė klaviatūrai (pvz. RUN SKAI, DIR, EXIT, skaičius programai)
                 kelias eilutes galima atskirti ';', pvz. RUN CIKL;RUN CIKL
  (tuščia)       vienas žingsnis
  .s [n]         n žingsnių (rodomos ir VM komandos)
  .r             vykdyti, kol OS neturi darbo (laukia įvedimo)
  .v             ar .r metu rodyti VM komandas (įjungti/išjungti)
  .p             procesų sąrašas
  .res           resursų sąrašas
  .m <blokas>    RM atminties blokas (hex)
  .h             pagalba
  .q             išeiti"""


def utf8(text):
    # Ekranas gauna baitus (latin-1 simboliais), OS juos siunčia UTF-8 koduote.
    return text.encode('latin-1').decode('utf-8', errors='replace')


class Console:
    def __init__(self, folder):
        self.machine = RealMachine(folder)
        self.kernel = self.machine.kernel
        self.show_user = False
        self.screen_line = ''

    def print_events(self, events, show_user=True):
        for text in events:
            if show_user or not text.startswith('    VM '):
                print('[%5d] %s' % (self.machine.steps, text))
        self.flush_screen()

    def flush_screen(self):
        for kind, text in self.machine.output:
            self.screen_line += text
            while '\n' in self.screen_line:
                line, self.screen_line = self.screen_line.split('\n', 1)
                print('        EKRANAS> ' + utf8(line))
        self.machine.output.clear()

    def step(self, count, show_user=True):
        for i in range(count):
            if self.kernel.halted:
                return
            self.print_events(self.machine.step(), show_user)

    def run(self):
        for i in range(100000):
            if self.machine.is_waiting():
                break
            self.step(1, self.show_user)
        if self.screen_line:
            print('        EKRANAS> ' + utf8(self.screen_line))
            self.screen_line = ''

    def show_processes(self):
        print('%-4s %-26s %-7s %4s  %-22s %s' % ('ID', 'Vardas', 'Būsena', 'Pr.', 'Tėvas', 'Laukia resurso'))
        for p in self.kernel.processes:
            waits = ''
            for res in self.kernel.resources.values():
                if any(w[0] is p for w in res.waiting):
                    waits = res.name
            parent = p.parent.label() if p.parent else '-'
            print('%-4d %-26s %-7s %4d  %-22s %s' % (p.id, p.name, p.state, p.priority, parent, waits))

    def show_resources(self):
        for res in self.kernel.resources.values():
            waiting = ', '.join('%s(%d)' % (w[0].label(), w[1]) for w in res.waiting)
            print('%-24s elementų: %-4d laukia: %s' % (res.name, len(res.elements), waiting or '-'))
            if res.elements and not res.reusable:
                print('    ' + describe([e.content for e in res.elements]))

    def show_block(self, block):
        for i in range(16):
            address = block * 16 + i
            word = self.machine.memory.read_word(address)
            print('%04X  %s  %s' % (address, word.hex().upper(), word.decode('latin-1')
                                    if all(32 <= b < 127 for b in word) else ''))

    def command(self, line):
        words = line.split()
        if line == '':
            self.step(1)
        elif words[0] == '.s':
            self.step(int(words[1]) if len(words) > 1 else 1)
        elif words[0] == '.r':
            self.run()
        elif words[0] == '.v':
            self.show_user = not self.show_user
            print('VM komandos rodomos' if self.show_user else 'VM komandos nerodomos')
        elif words[0] == '.p':
            self.show_processes()
        elif words[0] == '.res':
            self.show_resources()
        elif words[0] == '.m' and len(words) == 2:
            self.show_block(int(words[1], 16))
        elif words[0] == '.h':
            print(HELP)
        elif words[0] == '.q':
            sys.exit()
        elif line.startswith('.'):
            print('Nežinoma komanda, žr. .h')
        else:
            for part in line.split(';'):
                if part.strip():
                    self.print_events(self.machine.type_line(part.strip()))

    def loop(self):
        print('Į diską įrašyta programų: %d. Sistemos paleidimas:' % self.machine.files)
        self.run()
        print(HELP)
        while not self.kernel.halted:
            try:
                line = input('> ').strip()
            except EOFError:
                break
            try:
                self.command(line)
            except ValueError:
                print('Neteisingas skaičius')


if __name__ == '__main__':
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'programos')
    Console(folder).loop()
