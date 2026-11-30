"""Run with OpenOffice's own Python/UNO runtime (Python 2.7 compatible)."""
from __future__ import print_function
import json
import os
import subprocess
import sys
import time
import uuid

def prop(name, value):
    result = PropertyValue()
    result.Name, result.Value = name, value
    return result


def main():
    global uno, PropertyValue
    with open(sys.argv[1], 'rb') as stream:
        request = json.loads(stream.read().decode('utf-8'))
    sys.path.insert(0, os.path.dirname(request['executable']))
    import uno
    from com.sun.star.beans import PropertyValue
    pipe = 'muta_' + uuid.uuid4().hex
    process = subprocess.Popen([
        request['executable'], '-env:UserInstallation=' + uno.systemPathToFileUrl(request['profile']),
        '-headless', '-nologo', '-nodefault', '-norestore', '-nofirststartwizard',
        '-accept=pipe,name=' + pipe + ';urp;StarOffice.ComponentContext'],
        creationflags=0x08000000 if os.name == 'nt' else 0)
    desktop, document = None, None
    try:
        local = uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
        deadline = time.time() + 30
        while True:
            try:
                context = resolver.resolve('uno:pipe,name=' + pipe + ';urp;StarOffice.ComponentContext')
                break
            except Exception:
                if time.time() >= deadline:
                    raise RuntimeError('OpenOffice did not start its UNO bridge')
                time.sleep(.2)
        desktop = context.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', context)
        document = desktop.loadComponentFromURL(uno.systemPathToFileUrl(request['source']), '_blank', 0,
            (prop('Hidden', True), prop('ReadOnly', True), prop('MacroExecutionMode', 0), prop('UpdateDocMode', 0)))
        if document is None:
            raise RuntimeError('OpenOffice could not open this document')
        properties = [prop('FilterName', request['filter']), prop('Overwrite', True)]
        if request.get('filter_options'):
            properties.append(prop('FilterOptions', request['filter_options']))
        if request.get('pdf'):
            data = tuple(prop(name, value) for name, value in request['pdf'].items())
            properties.append(prop('FilterData', uno.Any('[]com.sun.star.beans.PropertyValue', data)))
        document.storeToURL(uno.systemPathToFileUrl(request['destination']), tuple(properties))
    finally:
        if document is not None:
            document.close(True)
        if desktop is not None:
            desktop.terminate()
        if process.poll() is None:
            process.terminate()
        process.wait()


if __name__ == '__main__':
    main()
