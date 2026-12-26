import random

from cpu import CPU
from devices import HardDisk, Keyboard, Screen, ChannelDevice
from kernel import Kernel
from memory import Memory
from processes import start_stop


class RealMachine:
    def __init__(self, programs_folder):
        self.random = random.Random()
        self.output = []
        self.memory = Memory(0x0C00)
        self.disk = HardDisk()
        self.keyboard = Keyboard()
        self.screen = Screen(self.output)
        self.cpu = CPU(self.memory)
        self.channels = ChannelDevice(self.cpu, self.memory, self.disk, self.keyboard, self.screen)
        self.cpu.channels = self.channels
        self.files = self.disk.load_folder(programs_folder)
        self.kernel = Kernel(self)
        self.kernel.boot(start_stop)
        self.steps = 0

    def step(self):
        self.steps += 1
        return self.kernel.step()

    def type_line(self, line):
        self.keyboard.lines.append(line[:64])
        self.kernel.events = []
        self.kernel.model_release('Klaviatūros įvestis', None)
        return self.kernel.events

    def is_waiting(self):
        return self.kernel.is_waiting()
