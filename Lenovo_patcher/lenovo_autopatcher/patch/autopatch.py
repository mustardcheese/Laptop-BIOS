#! /usr/bin/python
from argparse import RawTextHelpFormatter
import sys
import argparse
import binascii
import uuid
import os
import subprocess
import shutil
import glob
import platform


parser = argparse.ArgumentParser(prog="autopatch",
                                 epilog="Credits go to all the great folks at "
                                        "https://www.badcaps.net/forum/showthread.php?t=65996\n"
                                        "Autopatcher script developed by Knucklegrumble.",
                                 description="Patch Lenovo BIOS dump to generate a Supervisor Password Unlock flashable file.\n"
                                             "Works on all Lenovo laptosp up to the 8th generation.")
parser.formatter_class = RawTextHelpFormatter

parser.add_argument('--howto', action='store_true', help='show HOW TO instructions')
parser.add_argument('source', metavar='BIN', nargs='?', help='original bios dump file')

args = parser.parse_args()


def guid_to_hex(guid):
    """Convert a Microsoft GUID to a hex string"""
    guid = uuid.UUID(guid).hex
    g = binascii.unhexlify(guid)

    data1 = g[0:4][::-1]
    data2 = g[4:6][::-1]
    data3 = g[6:8][::-1]
    data4 = g[8:]

    components = [data1, data2, data3, data4]

    hex_bytes = [binascii.hexlify(d) for d in components]
    decoded = [bytes.decode(b) for b in hex_bytes]

    # return '-'.join(decoded)
    return ''.join(decoded).encode('ascii')


def path_to(filepath):
    exec_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), os.pardir)
    return os.path.join(exec_path, filepath)


def load_file(source_file):
    with open(source_file, 'rb') as f:
        content = f.read()

    return binascii.hexlify(content).decode()


def replace(body, content, guid):
    hex_guid = guid_to_hex(guid).decode()
    offset = body.find(hex_guid)
    length = len(content) + offset
    return body[:offset] + content + body[length:]


def write_to_file(content, destination_path):
    with open(destination_path, 'wb') as fb:
        fb.write(binascii.unhexlify(content.encode('ascii')))


def patch(source_file):
    if not os.path.exists(source_file):
        print('File "' + source_file + '" not found.')
        exit()

    file = os.path.splitext(source_file)
    patched_filename = file[0]+'_PATCHED'+file[1]
    shutil.copyfile(source_file, patched_filename)

    executable = None
    if platform.system() == 'Windows':
        executable = 'UEFIReplace.exe'
    elif platform.system() == 'Linux':
        executable = 'UEFIReplace'
    else:
        print('OS not supported')
        exit()

    print('Using UEFIReplace to inject DXE drivers...')
    path = path_to('patch/DXE/*')
    drivers = glob.glob(path)

    for driver in drivers:
        name = os.path.basename(driver)
        guid = os.path.splitext(name)[0]
        code = subprocess\
            .call([path_to('tools/'+executable), patched_filename, guid, '07', driver, '-asis', '-o', 'temp.bin'],
                  stdout=subprocess.PIPE)

        os.remove(patched_filename)

        if code > 0:
            print(source_file + ' is corrupted or does not contain a correct dump.')
            print('There was an error... Aborting.')
            exit()

        os.rename('temp.bin', patched_filename)

    clean(patched_filename)


def clean(source_file):
    source = load_file(source_file)

    # print('Checking if image needs cleaning up...')
    if not needs_cleaning(source):
        # print('Nope.')
        clean_filename = source_file
    else:
        print('Cleaning NVRAM region...')
        # print('Yep. Cleaning up NVRAM region...')
        patched = os.path.splitext(source_file)
        clean_filename = patched[0]+'_CLEAN'+patched[1]

        patches = glob.glob(path_to('patch/NVRAM/*'))
        for p in patches:
            name = os.path.basename(p)
            guid = os.path.splitext(name)[0]
            content = load_file(p)
            source = replace(source, content, guid)

        write_to_file(source, clean_filename)
        os.remove(source_file)

    print('Done.')

    if args.howto:
        show_how_to(clean_filename)
    else:
        print('')
        print('PATCH FILE: ' + clean_filename)
        print('')
        print('Good luck.')


def show_how_to(clean_file=None):
    if not clean_file:
        clean_file = 'the generated patch file'
        print('')
        print('-= INSTRUCTIONS =-')
        print('')
        print('First use command "autopatch <original_bios_binaries>" to generate the patch image to flash.')

    print('')
    print('[ HOW TO USE THE PATCH ]')
    print('STEP 1: Flash and replace current BIOS with ' + clean_file)
    print('STEP 2: Boot the machine')
    print('STEP 3: Press ENTER/F1/etc. to enter BIOS settings')
    print('STEP 4: Enter any character when asked for Supervisor Password')
    print('STEP 5: Press enter when it shows Hardware ID')
    print('STEP 6: Press space bar 2x when asked')
    print('STEP 7: Turn off machine')
    print('STEP 8: Restore original BIOS')
    print('STEP 9: Reset BIOS settings to factory default')
    print('')
    print('[ NOTES ]')
    print('When booting the patched BIOS you might have to:')
    print(' - Hold the anti-tamper switch down the whole time (use tape)')
    print(' - Remove the hard disk or replace it with a locked one')
    print('')
    print('For questions and feedback visit')
    print('https://www.badcaps.net/forum/showthread.php?p=981152')
    print('')
    print('Good luck.')


def needs_cleaning(body):
    hex_guid = guid_to_hex('{AAF32C78-947B-439A-A180-2E144EC37792}').decode()
    offset = body.find(hex_guid)
    return offset >= 0


filename = args.source

if not filename:
    if args.howto:
        show_how_to()
    else:
        print('usage: autopatch [-h] [--howto] [BIN]')
else:
    patch(filename)
