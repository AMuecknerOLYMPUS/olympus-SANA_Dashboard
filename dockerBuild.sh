#!/bin/sh
# Run only in SANA directory


#build website
#cd frontend
#npm run build
#cd ..
#copy website to backend
cp -r frontend/build/* backend/htmlBuild
cp -r frontend/config.html backend/htmlBuild/static

# remove old docker files
# sudo rm docker/deliveryDocker/sana-dashboard_latest.tar

sudo docker compose build

# Definiere den Pfad für das Backup-Verzeichnis
BACKUP_DIR="./docker/deliveryDocker"

# Liste der Docker Images, die exportiert werden sollen
# Format: image_name:tag
IMAGES=("sana-dashboard:latest")

# Exportiere jedes Docker Image in eine tar-Datei
for image in "${IMAGES[@]}"
do
  sudo docker save -o "$BACKUP_DIR/$(echo $image | tr ':' '_').tar" $image
done

sudo chmod -R 777 docker/deliveryDocker/sana-dashboard_latest.tar

cp ./backend/config.json $BACKUP_DIR/config.json

cd docker/deliveryDocker/

# sudo docker compose up

# Ab hier Push to cloud
# Umgebungsvariablen direkt aus dem lokalen Verzeichnis laden
# ENV_FILE=".env"
# if [ -f "$ENV_FILE" ]; then
#   export $(grep -v '^#' "$ENV_FILE" | xargs)
# fi

# if [ -z "$NAS_USER" ] || [ -z "$NAS_PASSWORD" ]; then
#   echo "Username or password not set. Exiting."
#   exit 1
# fi

# echo ".env file loaded."

# sftp $NAS_USER@$NAS_SERVER <<EOF
# put docker/deliveryDocker/sana-dashboard_latest.tar $NAS_SHARE
# bye
# EOF

echo "Backup abgeschlossen."