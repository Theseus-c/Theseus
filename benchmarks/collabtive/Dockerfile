FROM php:5.6-apache

# Update stretch repositories
RUN sed -i -e 's/deb.debian.org/archive.debian.org/g' \
           -e 's|security.debian.org|archive.debian.org/|g' \
           -e '/stretch-updates/d' /etc/apt/sources.list

RUN apt-get update && \
    apt-get install -y --allow-unauthenticated wget unzip vim && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* && \
    docker-php-ext-install mysqli pdo pdo_mysql mysql mbstring pcntl
RUN pecl install xdebug-2.5.5 && docker-php-ext-enable xdebug

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R www-data:www-data /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

WORKDIR /var/www/html

COPY collabtive/Collabtive.zip .

RUN unzip Collabtive.zip && \
    rm Collabtive.zip && \
    mv Collabtive/* . && \
    chown -R www-data:www-data . && \
	chmod a+w ./* && \
	chmod a+x ./*

RUN sed -i -e "s/\$db_host = \"\"/\$db_host = \"mysql\"/g" \
           -e "s/\$db_name = \"\"/\$db_name = \"collabtive\"/g" \
		   -e "s/\$db_user = \"\"/\$db_user = \"collabtive\"/g" \
		   -e "s/\$db_pass = \"\"/\$db_pass = \"collabtive_password\"/g" ./config/standard/config.php

RUN sed -i -e "s/true/false/g" ./config/standard/installedPlugins.json

RUN echo "xdebug.mode=coverage" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini

EXPOSE 80

CMD ["apache2-foreground"]
