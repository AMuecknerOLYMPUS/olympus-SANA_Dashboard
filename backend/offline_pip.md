Download pip packages for offline installation
==============================================

Not necessary when using Python 3.10.12 (Ubuntu 2022.04 LTS).
The packages were already downloaded to `offline_pip/`.
Skip to the install section.

Create the dependency file `requirements.txt`:

    . .venv/bin/activate
    pip3 freeze > requirements.txt

Download packages from the dependency file:

    mkdir offline_pip
    pip3 download -r requirements.txt -d offline_pip




Install offline packages
========================

    pip3 install -r requirements.txt --no-index --find-links offline_pip




