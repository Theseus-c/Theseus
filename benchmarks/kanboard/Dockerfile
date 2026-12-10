FROM kanboard/kanboard:v1.2.44

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R nginx:nginx /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

# Install build dependencies, xdebug, and pcntl
RUN apk add --no-cache --virtual .build-deps \
    $PHPIZE_DEPS \
    && apk add --no-cache \
    linux-headers \
    && apk add vim \
    && apk add --no-cache php83-xdebug \
    && apk add --no-cache php83-pcntl \
    && apk del .build-deps

# Configure PHP for xdebug coverage
RUN echo "zend_extension=xdebug" >> /etc/php83/conf.d/50_xdebug.ini \
    && echo "xdebug.mode=coverage" >> /etc/php83/conf.d/50_xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /etc/php83/conf.d/50_xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /etc/php83/conf.d/50_xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /etc/php83/conf.d/50_xdebug.ini

# Set proper permissions
RUN chown -R nginx:nginx /var/www/html/*.php

EXPOSE 80
