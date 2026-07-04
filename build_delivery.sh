#!/bin/sh
# Run this script to build a package with frontend, backend and installation
# scripts that can be delivered to the customer



# build frontend

cd frontend
npm run build
cp -r build/ ../delivery/
sudo cp -r build/* /var/www/html/
cd ..


# copy backend

cp backend/* delivery/



# additional documentation and scripts are already in deliver/